"""Global hotkeys: Ctrl+0 (tap = hands-free listening that auto-stops, hold = push-to-talk; also brings ADA back),
Ctrl+Q (stop everything and hide ADA) and Esc (stop). Keys injected by the agent itself are ignored. Ctrl+0 is
swallowed so it doesn't also reset the zoom in the app under the cursor; Ctrl+Q is swallowed only while ADA is
visible, so other apps keep their own Ctrl+Q while ADA is hidden."""

import logging
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("antigravity.hotkey")

WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
VK_ZERO, VK_NUMPAD0, VK_ESCAPE, VK_CONTROL = 0x30, 0x60, 0x1B, 0x11
VK_Q, VK_SHIFT, VK_MENU = 0x51, 0x10, 0x12
LLKHF_INJECTED = 0x10


def _key_down(vk: int) -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


def _ctrl_down() -> bool:
    return _key_down(VK_CONTROL)


def _ctrl_only() -> bool:
    return _ctrl_down() and not _key_down(VK_SHIFT) and not _key_down(VK_MENU)


class GlobalHotkeyManager:
    def __init__(
        self,
        on_ptt_start: Optional[Callable[[], None]] = None,
        on_ptt_stop: Optional[Callable[[float], None]] = None,
        on_emergency_stop: Optional[Callable[[], None]] = None,
        on_hide: Optional[Callable[[], None]] = None,
    ):
        self.on_ptt_start = on_ptt_start
        self.on_ptt_stop = on_ptt_stop
        self.on_emergency_stop = on_emergency_stop
        self.on_hide = on_hide
        self.hide_armed = True  # True while ADA is on screen
        self._q_held = False
        self._is_ptt_active = False
        self._pressed_at = 0.0
        self._listener = None
        self._lock = threading.Lock()
        self._active_keys = set()

    def _filter(self, msg, data) -> bool:
        if data.flags & LLKHF_INJECTED:
            return False
        vk = data.vkCode
        if vk in (VK_ZERO, VK_NUMPAD0):
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                if self._is_ptt_active:
                    self._listener.suppress_event()
                if _ctrl_down():
                    self._press()
                    self._listener.suppress_event()
            elif msg in (WM_KEYUP, WM_SYSKEYUP) and self._is_ptt_active:
                self._release()
                self._listener.suppress_event()
        elif vk == VK_Q:
            if msg == WM_KEYDOWN and (self._q_held or (self.hide_armed and _ctrl_only())):
                if not self._q_held:  # first press; key-repeat while held is swallowed too
                    self._q_held = True
                    self.hide_armed = False
                    logger.info("Ctrl+Q pressed")
                    if self.on_hide:
                        self.on_hide()
                self._listener.suppress_event()
            elif msg == WM_KEYUP and self._q_held:
                self._q_held = False
                self._listener.suppress_event()
        elif vk == VK_ESCAPE and msg == WM_KEYDOWN:
            if self.on_emergency_stop:
                self.on_emergency_stop()
        return True

    def _press(self) -> None:
        with self._lock:
            if self._is_ptt_active:
                return
            self._is_ptt_active = True
            self._pressed_at = time.monotonic()
        logger.info("Ctrl+0 pressed")
        if self.on_ptt_start:
            self.on_ptt_start()

    def _release(self) -> None:
        with self._lock:
            if not self._is_ptt_active:
                return
            self._is_ptt_active = False
            held = time.monotonic() - self._pressed_at
        if self.on_ptt_stop:
            self.on_ptt_stop(held)

    def start(self) -> None:
        if self._listener is not None:
            return
        from pynput import keyboard
        self._listener = keyboard.Listener(win32_event_filter=self._filter)
        self._listener.daemon = True
        self._listener.start()
        logger.info("Global hotkeys active (Ctrl+0 talk, Ctrl+Q hide, Esc stop)")

    def stop(self) -> None:
        if self._listener:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
