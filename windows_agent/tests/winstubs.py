"""Stand-ins for Windows-only modules so the cross-platform logic can be tested on any OS."""

import ctypes
import sys
from unittest.mock import MagicMock

WIN_MODULES = [
    "win32api", "win32con", "win32gui", "win32process", "win32service", "win32clipboard",
    "win32com", "win32com.client", "pythoncom", "pywintypes", "winreg", "uiautomation", "comtypes", "winocr",
]


def install() -> None:
    if sys.platform == "win32":
        return
    if not hasattr(ctypes, "windll"):
        ctypes.windll = MagicMock(name="windll")
        ctypes.WinDLL = MagicMock(name="WinDLL")
    for name in WIN_MODULES:
        sys.modules.setdefault(name, MagicMock(name=name))
