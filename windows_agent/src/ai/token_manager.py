"""Authentication and Token Management for Antigravity API on Windows.
Automatically discovers tokens from Windows Credential Manager, token files,
or environment variables, and executes background OAuth token refresh.
"""

import base64
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import threading
import time
from typing import Any, Dict, Optional
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger("antigravity.auth")

# Credential Manager Structures
advapi32 = ctypes.windll.advapi32

class CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]

PCREDENTIAL = ctypes.POINTER(CREDENTIAL)
CredRead = advapi32.CredReadW
CredRead.argtypes = [wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(PCREDENTIAL)]
CredRead.restype = wintypes.BOOL

CredWrite = advapi32.CredWriteW
CredWrite.argtypes = [PCREDENTIAL, wintypes.DWORD]
CredWrite.restype = wintypes.BOOL

CredFree = advapi32.CredFree
CredFree.argtypes = [ctypes.c_void_p]

# Default obfuscated client credentials from Antigravity CLI binary
_CID_BYTES = bytes([107, 106, 109, 107, 106, 106, 108, 106, 108, 106, 111, 99, 107, 119, 46, 55, 50, 41, 41, 51, 52, 104, 50, 104, 107, 54, 57, 40, 63, 104, 105, 111, 44, 46, 53, 54, 53, 48, 50, 110, 61, 110, 106, 105, 63, 42, 116, 59, 42, 42, 41, 116, 61, 53, 53, 61, 54, 63, 47, 41, 63, 40, 57, 53, 52, 46, 63, 52, 46, 116, 57, 53, 55])
_SEC_BYTES = bytes([29, 21, 25, 9, 10, 2, 119, 17, 111, 98, 28, 13, 8, 110, 98, 108, 22, 62, 22, 16, 107, 55, 22, 24, 98, 41, 2, 25, 110, 32, 108, 43, 30, 27, 60])

DEFAULT_CLIENT_ID = os.getenv("ANTIGRAVITY_CLIENT_ID") or bytes([b ^ 0x5A for b in _CID_BYTES]).decode("utf-8")
DEFAULT_CLIENT_SECRET = os.getenv("ANTIGRAVITY_CLIENT_SECRET") or bytes([b ^ 0x5A for b in _SEC_BYTES]).decode("utf-8")

OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"


class TokenManager:
    """Manages Google OAuth tokens for Antigravity, including auto-refresh."""

    def __init__(
        self,
        token_path: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        auto_refresh_loop: bool = True
    ):
        self.client_id = client_id or DEFAULT_CLIENT_ID
        self.client_secret = client_secret or DEFAULT_CLIENT_SECRET
        self.token_path = token_path
        self._lock = threading.Lock()
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.expiry_epoch: float = 0.0
        self.user_email: Optional[str] = None
        self.user_name: Optional[str] = None
        self._loaded_from_credman: bool = False
        self._running = True

        self._load_token()

        if auto_refresh_loop:
            self._start_background_refresh()

    def _read_from_credman(self) -> Optional[Dict[str, Any]]:
        """Reads stored OAuth token directly from Windows Credential Manager ('gemini:antigravity')."""
        try:
            pcred = PCREDENTIAL()
            if CredRead("gemini:antigravity", 1, 0, ctypes.byref(pcred)):
                blob = bytes(pcred.contents.CredentialBlob[:pcred.contents.CredentialBlobSize])
                CredFree(pcred)
                text = blob.decode("utf-8")
                data = json.loads(text)
                return data
        except Exception as e:
            logger.debug(f"CredRead error: {e}")
        return None

    def _save_to_credman(self, token_data: Dict[str, Any]) -> bool:
        """Persists updated token data back into Windows Credential Manager."""
        try:
            raw = json.dumps(token_data).encode("utf-8")
            blob_type = ctypes.c_byte * len(raw)
            blob = blob_type.from_buffer_copy(raw)

            cred = CREDENTIAL()
            cred.Flags = 0
            cred.Type = 1  # CRED_TYPE_GENERIC
            cred.TargetName = "gemini:antigravity"
            cred.Comment = "Google Antigravity Desktop Token"
            cred.CredentialBlobSize = len(raw)
            cred.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_byte))
            cred.Persist = 2  # CRED_PERSIST_LOCAL_MACHINE
            cred.AttributeCount = 0
            cred.Attributes = None
            cred.TargetAlias = None
            cred.UserName = "antigravity"

            return bool(CredWrite(ctypes.byref(cred), 0))
        except Exception as e:
            logger.warning(f"Failed to persist refreshed token to Credential Manager: {e}")
            return False

    def _locate_token_file(self) -> Optional[Path]:
        """Locates the antigravity token file across OS, WSL, and workspace."""
        candidates = []
        if self.token_path:
            candidates.append(Path(self.token_path))

        candidates.append(Path("token.json"))
        candidates.append(Path(".antigravity_token.json"))

        home = Path.home()
        candidates.append(home / ".gemini" / "antigravity-cli" / "antigravity-oauth-token")
        candidates.append(home / ".gemini" / "antigravity" / "antigravity-oauth-token")

        if os.name == "nt":
            candidates.append(Path(r"\\wsl.localhost\Ubuntu\home\soulc\.gemini\antigravity-cli\antigravity-oauth-token"))
            candidates.append(Path(r"\\wsl$\Ubuntu\home\soulc\.gemini\antigravity-cli\antigravity-oauth-token"))

        for p in candidates:
            try:
                if p.is_file():
                    return p
            except OSError:
                continue

        return None

    def _load_token(self) -> None:
        """Loads access and refresh token from Credential Manager, env, or file."""
        # 1. Check environment variables
        env_access = os.getenv("ANTIGRAVITY_ACCESS_TOKEN")
        env_refresh = os.getenv("ANTIGRAVITY_REFRESH_TOKEN")

        if env_access:
            self.access_token = env_access
            self.refresh_token = env_refresh
            self.expiry_epoch = time.time() + 3600
            logger.info("Loaded token from environment variables")
            return

        # 2. Check Windows Credential Manager
        credman_data = self._read_from_credman()
        if credman_data and "token" in credman_data:
            tok = credman_data["token"]
            self.access_token = tok.get("access_token")
            self.refresh_token = tok.get("refresh_token")
            self.user_email = credman_data.get("id_token_email")
            self._loaded_from_credman = True

            # Calculate accurate expiry from ISO timestamp if present
            expiry_str = tok.get("expiry")
            if expiry_str:
                try:
                    dt = datetime.fromisoformat(expiry_str)
                    self.expiry_epoch = dt.timestamp()
                except Exception:
                    self.expiry_epoch = 0.0
            else:
                self.expiry_epoch = 0.0

            logger.info(f"Loaded token from Windows Credential Manager (email: {self.user_email})")
            if time.time() >= (self.expiry_epoch - 60):
                logger.info("Stored token is expired or expiring soon, triggering refresh...")
                self.refresh()
            return

        # 3. Check token file
        path = self._locate_token_file()
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    tok = data.get("token", data)
                    self.access_token = tok.get("access_token")
                    self.refresh_token = tok.get("refresh_token")
                    expires_in = tok.get("expires_in", 3600)
                    self.expiry_epoch = time.time() + float(expires_in)
                    self.user_email = data.get("id_token_email")
                    logger.info(f"Loaded token from file: {path}")
                    return
            except Exception as e:
                logger.warning(f"Failed to read token file {path}: {e}")

        logger.warning("No Antigravity token found in Credential Manager or files.")

    def get_access_token(self) -> str:
        """Returns a valid access token, auto-refreshing if expired or within 2 minutes of expiry."""
        with self._lock:
            if not self.access_token:
                self.refresh()
            elif time.time() >= (self.expiry_epoch - 120):
                logger.info("Token near expiration, refreshing...")
                self.refresh()
            return self.access_token or ""

    def refresh(self) -> bool:
        """Refreshes the OAuth access token via Google OAuth2 endpoint."""
        if not self.refresh_token:
            # Re-read from Credential Manager in case agy CLI refreshed it
            credman_data = self._read_from_credman()
            if credman_data and "token" in credman_data:
                tok = credman_data["token"]
                self.access_token = tok.get("access_token")
                self.refresh_token = tok.get("refresh_token")
                self.expiry_epoch = time.time() + float(tok.get("expires_in", 3600))
                return True

            logger.error("Cannot refresh: no refresh token available")
            return False

        logger.info("Initiating OAuth refresh with Google...")
        data = urllib.parse.urlencode({
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": self.refresh_token
        }).encode("utf-8")

        req = urllib.request.Request(
            OAUTH_TOKEN_URL,
            data=data,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "antigravity-desktop-agent"
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                new_access = result.get("access_token")
                expires_in = result.get("expires_in", 3600)

                if new_access:
                    self.access_token = new_access
                    self.expiry_epoch = time.time() + expires_in
                    logger.info(f"Token refreshed successfully. Expires in {expires_in}s")

                    # If loaded from Credential Manager, update it
                    if self._loaded_from_credman:
                        cached = self._read_from_credman() or {"token": {}}
                        cached["token"]["access_token"] = new_access
                        cached["token"]["expires_in"] = expires_in
                        self._save_to_credman(cached)

                    return True
        except Exception as e:
            logger.error(f"OAuth refresh failed: {e}")

        return False

    def _start_background_refresh(self) -> None:
        """Starts a background daemon thread that refreshes token proactively."""
        def _loop():
            while self._running:
                time.sleep(300)
                if not self._running:
                    break
                if self.expiry_epoch and (time.time() >= (self.expiry_epoch - 300)):
                    with self._lock:
                        try:
                            self.refresh()
                        except Exception as e:
                            logger.error(f"Background refresh error: {e}")

        t = threading.Thread(target=_loop, daemon=True, name="TokenManagerRefresh")
        t.start()

    def start_browser_login(self, callback: Optional[Any] = None) -> str:
        """Starts a local HTTP server and opens user's browser to authenticate with Google."""
        import http.server
        import socketserver
        import webbrowser

        port = 8085
        redirect_uri = f"http://127.0.0.1:{port}/oauth2callback"
        auth_url = (
            "https://accounts.google.com/o/oauth2/v2/auth?"
            + urllib.parse.urlencode({
                "client_id": self.client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "https://www.googleapis.com/auth/userinfo.email openid https://www.googleapis.com/auth/cloud-platform",
                "access_type": "offline",
                "prompt": "consent"
            })
        )

        class OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass  # Silence default stderr logging

            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)

                if "code" in params:
                    code = params["code"][0]
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(b"""
                        <html><body style="font-family:Segoe UI,sans-serif;text-align:center;padding:60px;background:#0f172a;color:#f8fafc;">
                        <h2 style="color:#38bdf8;">&#10004; Authentication Successful!</h2>
                        <p style="color:#94a3b8;">Your Google Account has been connected to Antigravity Desktop Agent.</p>
                        <p>You can close this tab and return to the application.</p>
                        </body></html>
                    """)
                    threading.Thread(
                        target=self.server.token_manager._exchange_code_and_save,
                        args=(code, redirect_uri, callback),
                        daemon=True
                    ).start()
                else:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b"Authorization failed: no code provided.")

        def _run_server():
            try:
                with socketserver.TCPServer(("127.0.0.1", port), OAuthCallbackHandler) as httpd:
                    httpd.token_manager = self
                    httpd.handle_request()  # Handle single callback request
            except Exception as e:
                logger.error(f"OAuth server error: {e}")
                if callback:
                    callback(False, "", str(e))

        t = threading.Thread(target=_run_server, daemon=True, name="OAuthCallbackServer")
        t.start()

        # Open in default browser
        webbrowser.open(auth_url)
        return auth_url

    def _exchange_code_and_save(
        self,
        code: str,
        redirect_uri: str,
        callback: Optional[Any] = None
    ) -> None:
        """Exchanges authorization code for access and refresh tokens and stores in Credential Manager."""
        try:
            data = urllib.parse.urlencode({
                "code": code,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code"
            }).encode("utf-8")

            req = urllib.request.Request(
                OAUTH_TOKEN_URL,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "antigravity-desktop-agent"}
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))

            access_token = result.get("access_token")
            refresh_token = result.get("refresh_token")
            expires_in = result.get("expires_in", 3600)
            id_token = result.get("id_token")

            # Extract email from id_token or userinfo endpoint
            email = None
            if id_token and "." in id_token:
                try:
                    payload_b64 = id_token.split(".")[1]
                    payload_b64 += "=" * (-len(payload_b64) % 4)
                    payload_json = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
                    email = payload_json.get("email")
                except Exception:
                    pass

            if not email and access_token:
                try:
                    userinfo_req = urllib.request.Request(
                        "https://www.googleapis.com/oauth2/v2/userinfo",
                        headers={"Authorization": f"Bearer {access_token}"}
                    )
                    with urllib.request.urlopen(userinfo_req, timeout=10) as uresp:
                        uinfo = json.loads(uresp.read().decode("utf-8"))
                        email = uinfo.get("email")
                except Exception:
                    pass

            token_data = {
                "token": {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": "Bearer",
                    "expires_in": expires_in,
                    "expiry": datetime.fromtimestamp(time.time() + expires_in).isoformat()
                },
                "id_token_email": email or "google_user"
            }

            self.access_token = access_token
            if refresh_token:
                self.refresh_token = refresh_token
            self.expiry_epoch = time.time() + expires_in
            self.user_email = email
            self._save_to_credman(token_data)

            logger.info(f"Successfully authenticated Google account: {email}")
            if callback:
                callback(True, email or "connected", "Google Account connected successfully!")
        except Exception as e:
            logger.error(f"Error exchanging OAuth code: {e}")
            if callback:
                callback(False, "", f"Failed to exchange code: {e}")

    def logout(self) -> bool:
        """Disconnects current Google account and clears credentials."""
        self.access_token = None
        self.refresh_token = None
        self.user_email = None
        self.expiry_epoch = 0.0
        empty_data = {"token": {}, "id_token_email": None}
        self._save_to_credman(empty_data)
        logger.info("Google Account disconnected.")
        return True

    def stop(self) -> None:
        self._running = False

