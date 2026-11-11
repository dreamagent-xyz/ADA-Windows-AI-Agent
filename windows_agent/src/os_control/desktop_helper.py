"""Windows Desktop and Window Station attachment helper.
Ensures worker threads attach to the interactive 'default' desktop on 'WinSta0'
prior to initializing UI Automation or executing window operations.
"""

import ctypes
from ctypes import wintypes
import logging
import win32con
import win32service

logger = logging.getLogger("antigravity.desktop_helper")

user32 = ctypes.windll.user32
SetThreadDesktop = user32.SetThreadDesktop
SetThreadDesktop.argtypes = [wintypes.HANDLE]
SetThreadDesktop.restype = wintypes.BOOL


def ensure_interactive_desktop() -> bool:
    """Attaches current thread to the interactive user desktop ('default')."""
    try:
        # Check current desktop
        tid = ctypes.windll.kernel32.GetCurrentThreadId()
        hdesk_cur = win32service.GetThreadDesktop(tid)
        cur_name = win32service.GetUserObjectInformation(hdesk_cur, win32service.UOI_NAME)
        if cur_name.lower() == "default":
            return True

        # Open 'default' desktop
        hdesk_target = win32service.OpenDesktop("default", 0, False, win32con.GENERIC_ALL)
        if hdesk_target:
            res = SetThreadDesktop(int(hdesk_target))
            if res:
                return True
    except Exception as e:
        logger.debug(f"ensure_interactive_desktop notice: {e}")
    return False

