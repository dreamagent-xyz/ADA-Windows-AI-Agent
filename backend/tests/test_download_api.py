# ADA landing page download API tests
import os
import re
import requests
import pytest

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
PARTS = sorted(__import__("pathlib").Path("/app/backend/downloads").glob("ADA-Setup.exe.part[0-9][0-9]"))
SIZE = sum(p.stat().st_size for p in PARTS)


# Download info endpoint
class TestDownloadInfo:
    def test_info(self):
        r = requests.get(f"{BASE_URL}/api/download/info", timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert d["available"] is True
        assert d["version"] == "2.1.0"
        assert d["filename"] == "ADA-Setup.exe"
        assert d["size_mb"] == round(SIZE / 1e6)
        assert d["size_bytes"] == SIZE
        assert re.fullmatch(r"[0-9a-f]{64}", d["sha256"])
        assert "_id" not in d


# Installer download endpoint (headers only / ranged)
class TestDownloadWindows:
    def test_headers(self):
        r = requests.get(f"{BASE_URL}/api/download/windows", stream=True, timeout=60)
        try:
            assert r.status_code == 200
            assert r.headers["content-type"].startswith("application/vnd.microsoft.portable-executable")
            cd = r.headers.get("content-disposition", "")
            assert "ADA-Setup.exe" in cd and "attachment" in cd
            first = next(r.iter_content(2))
            assert first[:2] == b"MZ"
        finally:
            r.close()

    def test_range(self):
        r = requests.get(f"{BASE_URL}/api/download/windows", headers={"Range": "bytes=0-1023"}, timeout=60)
        assert r.status_code in (200, 206)
        if r.status_code == 206:
            assert len(r.content) == 1024
            assert r.content[:2] == b"MZ"

    def test_head(self):
        r = requests.head(f"{BASE_URL}/api/download/windows", timeout=60)
        assert r.status_code == 200
        assert int(r.headers["content-length"]) == SIZE


# Full installer integrity (NSIS CRC bug regression)
class TestInstallerIntegrity:
    EXPECTED_SIZE = SIZE

    def test_full_download_matches_info_and_nsis_crc(self, tmp_path):
        import hashlib, subprocess, sys
        info = requests.get(f"{BASE_URL}/api/download/info", timeout=120).json()
        out = tmp_path / "ADA-Setup.exe"
        h = hashlib.sha256()
        with requests.get(f"{BASE_URL}/api/download/windows", stream=True, timeout=300) as r:
            assert r.status_code == 200
            assert int(r.headers["content-length"]) == self.EXPECTED_SIZE
            with open(out, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
                    h.update(chunk)
        assert out.stat().st_size == self.EXPECTED_SIZE
        assert h.hexdigest() == info["sha256"]
        res = subprocess.run([sys.executable, "/app/windows_agent/build/verify_installer.py", str(out)], capture_output=True, text=True)
        assert res.stdout.strip() == "OK", res.stdout
