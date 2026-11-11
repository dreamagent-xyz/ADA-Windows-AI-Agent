"""Native Win32 OS Integration Engine.
Provides window management, foreground focusing, mouse/keyboard input simulation
via SendInput, and clipboard management.
"""

import ctypes
from ctypes import wintypes
import logging
import time
from typing import Any, Dict, List, Optional, Tuple
import win32api
import win32con
import win32gui
import win32process

from .desktop_helper import ensure_interactive_desktop

logger = logging.getLogger("antigravity.win32")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = wintypes.SHORT

# Win32 INPUT Structures for SendInput
PUL = ctypes.POINTER(ctypes.c_ulong)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", PUL),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", PUL),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", INPUT_UNION),
    ]


# Constants
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYDOWN = 0x0000
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

VK_MAP = {
    "enter": win32con.VK_RETURN,
    "return": win32con.VK_RETURN,
    "tab": win32con.VK_TAB,
    "space": win32con.VK_SPACE,
    "backspace": win32con.VK_BACK,
    "delete": win32con.VK_DELETE,
    "esc": win32con.VK_ESCAPE,
    "escape": win32con.VK_ESCAPE,
    "win": win32con.VK_LWIN,
    "windows": win32con.VK_LWIN,
    "alt": win32con.VK_MENU,
    "ctrl": win32con.VK_CONTROL,
    "shift": win32con.VK_SHIFT,
    "up": win32con.VK_UP,
    "down": win32con.VK_DOWN,
    "left": win32con.VK_LEFT,
    "right": win32con.VK_RIGHT,
    "home": win32con.VK_HOME,
    "end": win32con.VK_END,
    "pageup": win32con.VK_PRIOR,
    "pagedown": win32con.VK_NEXT,
    "f1": win32con.VK_F1, "f2": win32con.VK_F2, "f3": win32con.VK_F3, "f4": win32con.VK_F4,
    "f5": win32con.VK_F5, "f6": win32con.VK_F6, "f7": win32con.VK_F7, "f8": win32con.VK_F8,
    "f9": win32con.VK_F9, "f10": win32con.VK_F10, "f11": win32con.VK_F11, "f12": win32con.VK_F12,
    "insert": win32con.VK_INSERT, "printscreen": 0x2C, "capslock": 0x14,
    "volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD,
    "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2, "media_play_pause": 0xB3,
}

EXTENDED_VKS = {0xAF, 0xAE, 0xAD, 0xB0, 0xB1, 0xB2, 0xB3, win32con.VK_UP, win32con.VK_DOWN, win32con.VK_LEFT,
                win32con.VK_RIGHT, win32con.VK_HOME, win32con.VK_END, win32con.VK_PRIOR, win32con.VK_NEXT,
                win32con.VK_INSERT, win32con.VK_DELETE}


class Win32Engine:
    """Manages Win32 window operations and native input simulation."""

    def __init__(self):
        ensure_interactive_desktop()

    # ---------------- Window Operations ---------------- #

    def enum_windows(self) -> List[Dict[str, Any]]:
        """Returns all open top-level windows with title, PID, process name, and bounds."""
        ensure_interactive_desktop()
        results: List[Dict[str, Any]] = []

        def callback(hwnd, _):
            if not win32gui.IsWindow(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                return True
            cls_name = win32gui.GetClassName(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            rect = win32gui.GetWindowRect(hwnd)
            is_visible = bool(win32gui.IsWindowVisible(hwnd))

            # Filter out invisible or 0-dimension background windows
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            if w <= 1 or h <= 1:
                return True

            results.append({
                "hwnd": hwnd,
                "title": title,
                "class_name": cls_name,
                "pid": pid,
                "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3], "width": w, "height": h},
                "visible": is_visible
            })
            return True

        try:
            win32gui.EnumWindows(callback, None)
        except Exception:
            pass

        return results

    def get_active_window(self) -> Optional[Dict[str, Any]]:
        """Returns metadata for the currently active foreground window."""
        ensure_interactive_desktop()
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or not win32gui.IsWindow(hwnd):
            return None

        title = win32gui.GetWindowText(hwnd).strip()
        cls_name = win32gui.GetClassName(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        rect = win32gui.GetWindowRect(hwnd)
        return {
            "hwnd": hwnd,
            "title": title,
            "class_name": cls_name,
            "pid": pid,
            "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]},
        }

    def find_window(self, title_query: str) -> Optional[Dict[str, Any]]:
        """Finds window by title substring."""
        ensure_interactive_desktop()
        query_lower = title_query.lower()
        windows = self.enum_windows()
        for w in windows:
            if query_lower in w["title"].lower():
                return w
        return None

    def focus_window(self, hwnd: int) -> bool:
        """Brings the specified window to the foreground."""
        ensure_interactive_desktop()
        if not win32gui.IsWindow(hwnd):
            return False

        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            else:
                win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

            # Bypass Windows SetForegroundWindow restrictions by attaching thread inputs
            fore_hwnd = win32gui.GetForegroundWindow()
            if fore_hwnd != hwnd:
                cur_thread_id = win32api.GetCurrentThreadId()
                fore_thread_id, _ = win32process.GetWindowThreadProcessId(fore_hwnd)
                user32.AttachThreadInput(cur_thread_id, fore_thread_id, True)
                user32.SetForegroundWindow(hwnd)
                user32.BringWindowToTop(hwnd)
                user32.AttachThreadInput(cur_thread_id, fore_thread_id, False)
            else:
                user32.SetForegroundWindow(hwnd)

            time.sleep(0.1)
            return True
        except Exception as e:
            logger.warning(f"focus_window error for HWND {hwnd}: {e}")
            return False

    def close_window(self, hwnd: int) -> bool:
        """Sends WM_CLOSE message to a window."""
        ensure_interactive_desktop()
        if not win32gui.IsWindow(hwnd):
            return False
        try:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            return True
        except Exception as e:
            logger.warning(f"close_window error: {e}")
            return False

    def minimize_window(self, hwnd: int) -> bool:
        if not win32gui.IsWindow(hwnd):
            return False
        win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
        return True

    def maximize_window(self, hwnd: int) -> bool:
        if not win32gui.IsWindow(hwnd):
            return False
        win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
        return True

    def restore_window(self, hwnd: int) -> bool:
        if not win32gui.IsWindow(hwnd):
            return False
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        return True

    # ---------------- Mouse Input via SendInput ---------------- #

    def _send_input(self, inputs: List[INPUT]) -> int:
        n = len(inputs)
        arr = (INPUT * n)(*inputs)
        return user32.SendInput(n, arr, ctypes.sizeof(INPUT))

    def mouse_move(self, x: int, y: int) -> None:
        """Moves mouse cursor to absolute screen coordinates (x, y)."""
        screen_w = user32.GetSystemMetrics(0)
        screen_h = user32.GetSystemMetrics(1)
        norm_x = int(x * (65535.0 / screen_w))
        norm_y = int(y * (65535.0 / screen_h))

        inp = INPUT()
        inp.type = INPUT_MOUSE
        inp.u.mi.dx = norm_x
        inp.u.mi.dy = norm_y
        inp.u.mi.mouseData = 0
        inp.u.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
        inp.u.mi.time = 0
        self._send_input([inp])

    def mouse_click(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left") -> None:
        """Clicks mouse at (x, y) or current location."""
        if x is not None and y is not None:
            self.mouse_move(x, y)
            time.sleep(0.05)

        if button == "right":
            down_flag = MOUSEEVENTF_RIGHTDOWN
            up_flag = MOUSEEVENTF_RIGHTUP
        elif button == "middle":
            down_flag = MOUSEEVENTF_MIDDLEDOWN
            up_flag = MOUSEEVENTF_MIDDLEUP
        else:
            down_flag = MOUSEEVENTF_LEFTDOWN
            up_flag = MOUSEEVENTF_LEFTUP

        down = INPUT(type=INPUT_MOUSE)
        down.u.mi.dwFlags = down_flag

        up = INPUT(type=INPUT_MOUSE)
        up.u.mi.dwFlags = up_flag

        self._send_input([down, up])

    def mouse_down(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left") -> None:
        """Presses mouse button down without releasing."""
        if x is not None and y is not None:
            self.mouse_move(x, y)
            time.sleep(0.02)

        flag = MOUSEEVENTF_LEFTDOWN
        if button == "right":
            flag = MOUSEEVENTF_RIGHTDOWN
        elif button == "middle":
            flag = MOUSEEVENTF_MIDDLEDOWN

        down = INPUT(type=INPUT_MOUSE)
        down.u.mi.dwFlags = flag
        self._send_input([down])

    def mouse_up(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left") -> None:
        """Releases pressed mouse button."""
        if x is not None and y is not None:
            self.mouse_move(x, y)
            time.sleep(0.02)

        flag = MOUSEEVENTF_LEFTUP
        if button == "right":
            flag = MOUSEEVENTF_RIGHTUP
        elif button == "middle":
            flag = MOUSEEVENTF_MIDDLEUP

        up = INPUT(type=INPUT_MOUSE)
        up.u.mi.dwFlags = flag
        self._send_input([up])

    def mouse_drag(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.3,
        steps: int = 15
    ) -> bool:
        """Drags mouse from (start_x, start_y) to (end_x, end_y)."""
        try:
            self.mouse_move(start_x, start_y)
            time.sleep(0.05)
            self.mouse_down(button="left")
            time.sleep(0.05)

            sleep_interval = duration / max(steps, 1)
            for s in range(1, steps + 1):
                cur_x = int(start_x + (end_x - start_x) * (s / steps))
                cur_y = int(start_y + (end_y - start_y) * (s / steps))
                self.mouse_move(cur_x, cur_y)
                time.sleep(sleep_interval)

            time.sleep(0.05)
            self.mouse_up(button="left")
            return True
        except Exception as e:
            logger.error(f"mouse_drag error: {e}")
            return False

    def mouse_double_click(self, x: Optional[int] = None, y: Optional[int] = None) -> None:
        self.mouse_click(x, y, button="left")
        time.sleep(0.08)
        self.mouse_click(x, y, button="left")

    def mouse_scroll(self, clicks: int = 1) -> None:
        """Scrolls mouse wheel. Positive = up, negative = down."""
        inp = INPUT(type=INPUT_MOUSE)
        inp.u.mi.dwFlags = MOUSEEVENTF_WHEEL
        inp.u.mi.mouseData = clicks * 120
        self._send_input([inp])

    # ---------------- Keyboard Input via SendInput ---------------- #

    def send_keys(self, text: str) -> None:
        """Types string text sending Unicode key events (handles bilingual Hindi & English)."""
        inputs: List[INPUT] = []
        for char in text:
            # Key down
            down = INPUT(type=INPUT_KEYBOARD)
            down.u.ki.wVk = 0
            down.u.ki.wScan = ord(char)
            down.u.ki.dwFlags = KEYEVENTF_UNICODE
            inputs.append(down)

            # Key up
            up = INPUT(type=INPUT_KEYBOARD)
            up.u.ki.wVk = 0
            up.u.ki.wScan = ord(char)
            up.u.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
            inputs.append(up)

        self._send_input(inputs)

    def press_key(self, key_name: str) -> None:
        """Presses and releases a single key (e.g. 'enter', 'tab', 'esc')."""
        key_lower = key_name.lower()
        vk = VK_MAP.get(key_lower)
        if not vk:
            if len(key_name) == 1:
                res = user32.VkKeyScanW(key_name)
                if res != -1:
                    vk = res & 0xFF
            else:
                return

        self.press_vk(vk)

    def press_vk(self, vk: int, times: int = 1) -> None:
        """Taps a virtual key `times` times (media/volume keys use the extended flag)."""
        ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
        inputs = []
        for _ in range(max(1, times)):
            down = INPUT(type=INPUT_KEYBOARD)
            down.u.ki.wVk = vk
            down.u.ki.dwFlags = KEYEVENTF_KEYDOWN | ext
            up = INPUT(type=INPUT_KEYBOARD)
            up.u.ki.wVk = vk
            up.u.ki.dwFlags = KEYEVENTF_KEYUP | ext
            inputs.extend([down, up])
        self._send_input(inputs)

    def press_hotkey(self, *keys: str) -> None:
        """Presses a combination of keys together (e.g. 'ctrl', 'c' or 'win', 'r')."""
        vk_list = []
        for k in keys:
            k_lower = k.lower()
            vk = VK_MAP.get(k_lower)
            if not vk and len(k) == 1:
                res = user32.VkKeyScanW(k)
                if res != -1:
                    vk = res & 0xFF
            if vk:
                vk_list.append(vk)

        # Press down in order
        downs = []
        for vk in vk_list:
            inp = INPUT(type=INPUT_KEYBOARD)
            inp.u.ki.wVk = vk
            inp.u.ki.dwFlags = KEYEVENTF_KEYDOWN | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0)
            downs.append(inp)
        self._send_input(downs)

        time.sleep(0.05)

        # Release in reverse order
        ups = []
        for vk in reversed(vk_list):
            inp = INPUT(type=INPUT_KEYBOARD)
            inp.u.ki.wVk = vk
            inp.u.ki.dwFlags = KEYEVENTF_KEYUP | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0)
            ups.append(inp)
        self._send_input(ups)

    # ---------------- Clipboard Management ---------------- #

    def get_clipboard_text(self) -> str:
        """Reads text from the Windows clipboard."""
        import win32clipboard
        try:
            win32clipboard.OpenClipboard()
            try:
                if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                    return win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT) or ""
            finally:
                win32clipboard.CloseClipboard()
        except Exception as e:
            logger.debug(f"get_clipboard_text error: {e}")
        return ""

    def set_clipboard_text(self, text: str) -> bool:
        """Sets the Windows clipboard text."""
        import win32clipboard
        try:
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
            return True
        except Exception as e:
            logger.debug(f"set_clipboard_text error: {e}")
            return False

