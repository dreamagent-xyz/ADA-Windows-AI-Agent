"""Structured Filesystem Operations for Windows OS.
Allows safe reading, writing, searching, and managing files and folders.
"""

import fnmatch
import logging
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
import win32api
import win32con

logger = logging.getLogger("antigravity.fs")


class FilesystemEngine:
    """Provides structured OS filesystem tools."""

    @staticmethod
    def read_file(path: str, max_bytes: int = 200000) -> Dict[str, Any]:
        """Reads file contents up to max_bytes."""
        p = Path(path).resolve()
        if not p.is_file():
            return {"success": False, "error": f"File does not exist: {p}"}

        try:
            size = p.stat().st_size
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                content = f.read(max_bytes)
            return {
                "success": True,
                "path": str(p),
                "size_bytes": size,
                "content": content,
                "truncated": size > max_bytes
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def write_file(path: str, content: str, append: bool = False) -> Dict[str, Any]:
        """Writes or appends content to a file."""
        p = Path(path).resolve()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = "a" if append else "w"
            with open(p, mode, encoding="utf-8") as f:
                f.write(content)
            return {
                "success": True,
                "path": str(p),
                "bytes_written": len(content.encode("utf-8")),
                "mode": "append" if append else "write"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def list_dir(path: str = ".", recursive: bool = False, max_items: int = 100) -> Dict[str, Any]:
        """Lists files and folders inside directory."""
        p = Path(path).resolve()
        if not p.is_dir():
            return {"success": False, "error": f"Directory not found: {p}"}

        items = []
        try:
            if recursive:
                for root, dirs, files in os.walk(p):
                    for d in dirs:
                        items.append({"name": d, "path": os.path.join(root, d), "type": "directory"})
                        if len(items) >= max_items:
                            break
                    for f in files:
                        items.append({"name": f, "path": os.path.join(root, f), "type": "file"})
                        if len(items) >= max_items:
                            break
                    if len(items) >= max_items:
                        break
            else:
                for entry in p.iterdir():
                    items.append({
                        "name": entry.name,
                        "path": str(entry),
                        "type": "directory" if entry.is_dir() else "file",
                        "size": entry.stat().st_size if entry.is_file() else None
                    })
                    if len(items) >= max_items:
                        break

            return {"success": True, "dir": str(p), "count": len(items), "items": items}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def search_files(pattern: str, root_dir: str = ".", max_results: int = 50) -> Dict[str, Any]:
        """Searches files by wildcard pattern (e.g. '*.docx', 'report*.pdf')."""
        root = Path(root_dir).resolve()
        if not root.is_dir():
            return {"success": False, "error": f"Root directory not found: {root}"}

        matches = []
        try:
            for dirpath, _, filenames in os.walk(root):
                for fn in filenames:
                    if fnmatch.fnmatch(fn.lower(), pattern.lower()):
                        fp = os.path.join(dirpath, fn)
                        matches.append({"name": fn, "path": fp})
                        if len(matches) >= max_results:
                            break
                if len(matches) >= max_results:
                    break

            return {"success": True, "pattern": pattern, "count": len(matches), "matches": matches}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def file_info(path: str) -> Dict[str, Any]:
        """Gets detailed file metadata."""
        p = Path(path).resolve()
        if not p.exists():
            return {"success": False, "error": "Path does not exist"}

        stat = p.stat()
        return {
            "success": True,
            "path": str(p),
            "is_file": p.is_file(),
            "is_dir": p.is_dir(),
            "size_bytes": stat.st_size,
            "created": time.ctime(stat.st_ctime),
            "modified": time.ctime(stat.st_mtime)
        }

    @staticmethod
    def delete_file(path: str) -> Dict[str, Any]:
        """Deletes a file."""
        p = Path(path).resolve()
        if not p.exists():
            return {"success": False, "error": "File does not exist"}
        try:
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
            return {"success": True, "deleted": str(p)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def open_with_default(path: str) -> Dict[str, Any]:
        """Opens file or directory in Windows default application (via ShellExecute)."""
        p = Path(path).resolve()
        if not p.exists():
            return {"success": False, "error": f"Path not found: {p}"}
        try:
            win32api.ShellExecute(0, "open", str(p), None, None, win32con.SW_SHOWNORMAL)
            return {"success": True, "opened": str(p)}
        except Exception as e:
            return {"success": False, "error": str(e)}

