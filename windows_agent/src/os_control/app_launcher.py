"""Cached Windows application discovery and launching.
Indexes Start Menu shortcuts, App Paths registry, Store/UWP apps (Get-StartApps) and URI schemes.
The index is persisted to disk so launches are instant from the first second.
"""

import difflib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import win32api
import win32con
import winreg

from ..config import APP_CACHE_PATH

logger = logging.getLogger("antigravity.launcher")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

KNOWN_PROGRAM_LOCATIONS = [
    r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    r"C:\Windows\System32\notepad.exe",
    r"C:\Windows\System32\calc.exe",
    r"C:\Windows\System32\mspaint.exe",
    r"C:\Windows\explorer.exe",
    r"C:\Windows\System32\cmd.exe",
    r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
    r"C:\Windows\System32\Taskmgr.exe",
]

COMMON_APP_MAP = {
    "notepad": r"C:\Windows\System32\notepad.exe",
    "notes": r"C:\Windows\System32\notepad.exe",
    "calculator": "calculator:",
    "calc": "calculator:",
    "paint": r"C:\Windows\System32\mspaint.exe",
    "explorer": r"C:\Windows\explorer.exe",
    "file explorer": r"C:\Windows\explorer.exe",
    "files": r"C:\Windows\explorer.exe",
    "my computer": r"C:\Windows\explorer.exe",
    "browser": "https://www.google.com",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "brave": "brave.exe",
    "whatsapp": "whatsapp:",
    "whatsapp web": "https://web.whatsapp.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "spotify": "spotify:",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe",
    "vlc": r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "vlc media player": r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "settings": "ms-settings:",
    "windows settings": "ms-settings:",
    "bluetooth": "ms-settings:bluetooth",
    "wifi": "ms-settings:network-wifi",
    "wi-fi": "ms-settings:network-wifi",
    "display settings": "ms-settings:display",
    "sound settings": "ms-settings:sound",
    "windows update": "ms-settings:windowsupdate",
    "camera": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "store": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "mail": "outlookmail:",
    "calendar": "outlookcal:",
    "maps": "bingmaps:",
    "terminal": "wt.exe",
    "cmd": r"C:\Windows\System32\cmd.exe",
    "command prompt": r"C:\Windows\System32\cmd.exe",
    "powershell": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
    "task manager": r"C:\Windows\System32\Taskmgr.exe",
    "control panel": "control.exe",
    "snipping tool": "ms-screenclip:",
}

NOISE_WORDS = re.compile(r"\b(app|application|the|my|please|program|software)\b", re.IGNORECASE)
PENALTY_WORDS = ("reset", "uninstall", "help", "manual", "readme", "skinned", "documentation", "release notes", "website")


class AppLauncher:
    """Discovers, indexes, and launches applications on Windows."""

    def __init__(self, auto_index: bool = True):
        self._cache: Dict[str, str] = dict(COMMON_APP_MAP)
        self._lock = threading.Lock()
        self._last_index_time = 0.0
        self._load_disk_cache()
        if auto_index:
            self.refresh_cache_async()

    def _load_disk_cache(self) -> None:
        try:
            if APP_CACHE_PATH.is_file():
                data = json.loads(APP_CACHE_PATH.read_text(encoding="utf-8"))
                self._cache.update(data)
                self._cache.update(COMMON_APP_MAP)
        except Exception as e:
            logger.debug(f"app cache load failed: {e}")

    def refresh_cache_async(self) -> None:
        threading.Thread(target=self.refresh_cache, daemon=True, name="AppLauncherIndex").start()

    @staticmethod
    def _store_apps() -> Dict[str, str]:
        try:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                capture_output=True, text=True, timeout=25, creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
            items = json.loads(res.stdout or "[]")
            if isinstance(items, dict):
                items = [items]
            return {i["Name"].lower(): "shell:AppsFolder\\" + i["AppID"] for i in items if i.get("Name") and i.get("AppID")}
        except Exception as e:
            logger.debug(f"Get-StartApps failed: {e}")
            return {}

    def refresh_cache(self) -> None:
        discovered: Dict[str, str] = {}
        discovered.update(self._store_apps())
        start_menu_dirs = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            Path(os.environ.get("ProgramData", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        ]
        for sdir in start_menu_dirs:
            if sdir.is_dir():
                try:
                    for p in sdir.rglob("*.lnk"):
                        discovered[p.stem.lower()] = str(p)
                except Exception as e:
                    logger.debug(f"Error scanning start menu {sdir}: {e}")
        for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root_key, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths") as k:
                    idx = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(k, idx)
                            idx += 1
                            with winreg.OpenKey(k, sub) as sk:
                                val, _ = winreg.QueryValueEx(sk, "")
                                if val and os.path.exists(val.strip('"')):
                                    discovered.setdefault(Path(sub).stem.lower(), val.strip('"'))
                        except OSError:
                            break
            except Exception:
                pass
        discovered.update(COMMON_APP_MAP)
        with self._lock:
            self._cache = discovered
            self._last_index_time = time.time()
        try:
            APP_CACHE_PATH.write_text(json.dumps(discovered), encoding="utf-8")
        except Exception:
            pass
        logger.info(f"AppLauncher indexed {len(discovered)} applications")

    def search_apps(self, query: str) -> List[Dict[str, str]]:
        q = query.lower().strip()
        with self._lock:
            hits = [{"name": n, "target": t} for n, t in self._cache.items() if q in n]
        return hits[:25]

    def resolve(self, name: str) -> Optional[str]:
        raw = NOISE_WORDS.sub(" ", name.lower()).strip()
        raw = re.sub(r"\s+", " ", raw)
        if not raw:
            return None
        with self._lock:
            if raw in self._cache:
                return self._cache[raw]
            candidates = []
            for k, v in self._cache.items():
                if raw in k or (len(k) >= 3 and k in raw):
                    penalty = 1000 if any(w in k for w in PENALTY_WORDS) else 0
                    candidates.append((penalty + abs(len(k) - len(raw)), v))
            if candidates:
                candidates.sort(key=lambda x: x[0])
                return candidates[0][1]
            close = difflib.get_close_matches(raw, list(self._cache.keys()), n=1, cutoff=0.78)
            if close:
                return self._cache[close[0]]
        return None

    def launch_app(self, app_name_or_path: str, args: str = "") -> Dict[str, Any]:
        raw = app_name_or_path.strip().strip('"')
        target = raw if (os.path.exists(raw) or raw.startswith(("http://", "https://"))) else (self.resolve(raw) or raw)

        if not os.path.exists(target) and ":" not in target and not target.startswith("shell:"):
            which_path = shutil.which(target) or shutil.which(target + ".exe")
            if which_path:
                target = which_path
            else:
                low = raw.lower()
                for known in KNOWN_PROGRAM_LOCATIONS:
                    if low in Path(known).stem.lower() and os.path.exists(known):
                        target = known
                        break
        try:
            if target.startswith("shell:AppsFolder"):
                win32api.ShellExecute(0, "open", "explorer.exe", target, None, win32con.SW_SHOWNORMAL)
                return {"success": True, "target": target, "method": "store_app"}
            if ":" in target and not Path(target).exists():
                win32api.ShellExecute(0, "open", target, args or None, None, win32con.SW_SHOWNORMAL)
                return {"success": True, "target": target, "method": "uri"}
            win32api.ShellExecute(0, "open", target, args or None, None, win32con.SW_SHOWNORMAL)
            return {"success": True, "target": target, "args": args}
        except Exception as e:
            logger.error(f"Failed to launch app '{app_name_or_path}': {e}")
            return {"success": False, "error": f"Could not open '{app_name_or_path}': {e}", "target": target}
