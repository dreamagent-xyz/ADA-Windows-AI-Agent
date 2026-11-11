"""High-level one-shot skills. Each finishes a whole user task in a single tool call,
which removes several AI round-trips (the biggest source of delay)."""

import datetime
import logging
import re
import subprocess
import time
import urllib.parse
from typing import Any, Dict, Optional

import win32api
import win32con
import win32gui

logger = logging.getLogger("antigravity.skills")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

MEDIA_KEYS = {
    "play": "media_play_pause", "pause": "media_play_pause", "play_pause": "media_play_pause", "resume": "media_play_pause",
    "next": "media_next", "previous": "media_prev", "prev": "media_prev", "stop": "media_stop",
    "volume_up": "volume_up", "volume_down": "volume_down", "mute": "volume_mute", "unmute": "volume_mute",
}


class Skills:
    def __init__(self, win32, launcher, uia_getter):
        self.win32 = win32
        self.launcher = launcher
        self._uia_getter = uia_getter

    def _wait_window(self, title_part: str, timeout: float) -> Optional[int]:
        end = time.time() + timeout
        while time.time() < end:
            win = self.win32.find_window(title_part)
            if win and win32gui.IsWindowVisible(win["hwnd"]):
                return win["hwnd"]
            time.sleep(0.25)
        return None

    def _open_whatsapp(self) -> Optional[int]:
        hwnd = self._wait_window("WhatsApp", 0.1)
        if hwnd:
            return hwnd
        target = None
        for hit in self.launcher.search_apps("whatsapp"):
            if hit["target"].startswith("shell:AppsFolder"):
                target = hit["target"]
                break
        try:
            if target:
                win32api.ShellExecute(0, "open", "explorer.exe", target, None, win32con.SW_SHOWNORMAL)
            else:
                win32api.ShellExecute(0, "open", "whatsapp:", None, None, win32con.SW_SHOWNORMAL)
        except Exception as e:
            logger.info(f"WhatsApp desktop launch failed: {e}")
            return None
        return self._wait_window("WhatsApp", 15.0)

    def _focus_composer(self, hwnd: int) -> None:
        try:
            uia = self._uia_getter()
            ctrl = uia.find_control("Type a message", hwnd=hwnd)
            if ctrl:
                ctrl.SetFocus()
        except Exception as e:
            logger.debug(f"composer focus via UIA failed: {e}")

    def whatsapp_send_message(self, contact: str, message: str, is_final_step: bool = True) -> Dict[str, Any]:
        """Opens WhatsApp Desktop, finds the chat and sends the message."""
        contact = (contact or "").strip()
        message = (message or "").strip()
        if not contact or not message:
            return {"success": False, "error": "Both contact and message are required."}
        digits = re.sub(r"[^\d+]", "", contact)
        if len(digits) >= 8 and digits.replace("+", "").isdigit():
            url = f"whatsapp://send?phone={digits.lstrip('+')}&text={urllib.parse.quote(message)}"
            win32api.ShellExecute(0, "open", url, None, None, win32con.SW_SHOWNORMAL)
            hwnd = self._wait_window("WhatsApp", 15.0)
            if not hwnd:
                return {"success": False, "error": "WhatsApp did not open."}
            self.win32.focus_window(hwnd)
            time.sleep(1.6)
            self.win32.press_key("enter")
            return {"success": True, "summary": f"Sent \"{message}\" to {contact} on WhatsApp."}

        hwnd = self._open_whatsapp()
        if not hwnd:
            q = urllib.parse.quote(message)
            win32api.ShellExecute(0, "open", f"https://web.whatsapp.com/send?text={q}", None, None, win32con.SW_SHOWNORMAL)
            return {"success": False, "error": "WhatsApp Desktop is not installed, so I opened WhatsApp Web with the message ready. Pick the chat to send it."}

        self.win32.focus_window(hwnd)
        time.sleep(0.9)
        self.win32.press_key("esc")
        time.sleep(0.15)
        self.win32.press_hotkey("ctrl", "alt", "/")
        time.sleep(0.45)
        self.win32.press_hotkey("ctrl", "a")
        self.win32.send_keys(contact)
        time.sleep(1.4)
        self.win32.press_key("down")
        time.sleep(0.25)
        self.win32.press_key("enter")
        time.sleep(0.9)
        self._focus_composer(hwnd)
        time.sleep(0.15)
        self.win32.send_keys(message)
        time.sleep(0.25)
        self.win32.press_key("enter")
        return {"success": True, "summary": f"Sent \"{message}\" to {contact} on WhatsApp."}

    def whatsapp_open_chat(self, contact: str) -> Dict[str, Any]:
        hwnd = self._open_whatsapp()
        if not hwnd:
            return {"success": False, "error": "WhatsApp Desktop could not be opened."}
        self.win32.focus_window(hwnd)
        time.sleep(0.8)
        self.win32.press_key("esc")
        self.win32.press_hotkey("ctrl", "alt", "/")
        time.sleep(0.45)
        self.win32.press_hotkey("ctrl", "a")
        self.win32.send_keys(contact)
        time.sleep(1.4)
        self.win32.press_key("down")
        time.sleep(0.2)
        self.win32.press_key("enter")
        return {"success": True, "summary": f"Opened the WhatsApp chat with {contact}."}

    def open_url(self, url: str) -> Dict[str, Any]:
        if not re.match(r"^[a-z][a-z0-9+.-]*:", url, re.IGNORECASE):
            url = "https://" + url
        win32api.ShellExecute(0, "open", url, None, None, win32con.SW_SHOWNORMAL)
        return {"success": True, "summary": f"Opened {url}."}

    def web_search(self, query: str, site: str = "google") -> Dict[str, Any]:
        q = urllib.parse.quote_plus(query)
        urls = {
            "google": f"https://www.google.com/search?q={q}",
            "youtube": f"https://www.youtube.com/results?search_query={q}",
            "bing": f"https://www.bing.com/search?q={q}",
            "amazon": f"https://www.amazon.in/s?k={q}",
            "flipkart": f"https://www.flipkart.com/search?q={q}",
            "maps": f"https://www.google.com/maps/search/{q}",
            "wikipedia": f"https://en.wikipedia.org/w/index.php?search={q}",
        }
        url = urls.get((site or "google").lower(), urls["google"])
        win32api.ShellExecute(0, "open", url, None, None, win32con.SW_SHOWNORMAL)
        return {"success": True, "summary": f"Searched {site or 'Google'} for {query}."}

    def play_youtube(self, query: str) -> Dict[str, Any]:
        """Finds the top YouTube result and starts playing it in the browser."""
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"
        try:
            import httpx
            html = httpx.get(url, timeout=6.0, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}).text
            m = re.search(r'"videoId":"([\w-]{11})"', html)
            if m:
                url = f"https://www.youtube.com/watch?v={m.group(1)}"
        except Exception as e:
            logger.info(f"YouTube lookup failed, opening search page: {e}")
        win32api.ShellExecute(0, "open", url, None, None, win32con.SW_SHOWNORMAL)
        return {"success": True, "summary": f"Playing {query} on YouTube."}

    def media_control(self, action: str, steps: int = 5) -> Dict[str, Any]:
        key = MEDIA_KEYS.get(action.lower().replace(" ", "_"))
        if not key:
            return {"success": False, "error": f"Unknown media action '{action}'."}
        from .win32_engine import VK_MAP
        times = max(1, int(steps)) if key in ("volume_up", "volume_down") else 1
        self.win32.press_vk(VK_MAP[key], times)
        return {"success": True, "summary": f"Done: {action.replace('_', ' ')}."}

    def set_volume(self, percent: int) -> Dict[str, Any]:
        from .win32_engine import VK_MAP
        percent = max(0, min(100, int(percent)))
        self.win32.press_vk(VK_MAP["volume_down"], 50)
        if percent:
            self.win32.press_vk(VK_MAP["volume_up"], round(percent / 2))
        return {"success": True, "summary": f"Volume set to {percent} percent."}

    @staticmethod
    def system_status() -> Dict[str, Any]:
        now = datetime.datetime.now()
        info: Dict[str, Any] = {
            "date": now.strftime("%A, %d %B %Y"),
            "time": now.strftime("%I:%M %p").lstrip("0"),
            "part_of_day": "morning" if now.hour < 12 else "afternoon" if now.hour < 17 else "evening" if now.hour < 21 else "night",
        }
        try:
            import psutil
            bat = psutil.sensors_battery()
            if bat:
                info["battery_percent"] = round(bat.percent)
                info["charging"] = bool(bat.power_plugged)
            info["cpu_percent"] = psutil.cpu_percent(interval=0.2)
            vm = psutil.virtual_memory()
            info["memory_used_percent"] = vm.percent
            info["uptime_hours"] = round((time.time() - psutil.boot_time()) / 3600, 1)
            disk = psutil.disk_usage("C:\\")
            info["disk_c_free_gb"] = round(disk.free / 1e9, 1)
        except Exception as e:
            logger.debug(f"psutil unavailable: {e}")
        return {"success": True, **info}

    def power_action(self, action: str) -> Dict[str, Any]:
        a = action.lower()
        cmds = {
            "lock": ["rundll32.exe", "user32.dll,LockWorkStation"],
            "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
            "shutdown": ["shutdown", "/s", "/t", "20"],
            "restart": ["shutdown", "/r", "/t", "20"],
            "cancel": ["shutdown", "/a"],
            "signout": ["shutdown", "/l"],
        }
        if a not in cmds:
            return {"success": False, "error": f"Unknown power action '{action}'."}
        subprocess.Popen(cmds[a], creationflags=NO_WINDOW)
        note = " in 20 seconds. Say cancel shutdown to stop it" if a in ("shutdown", "restart") else ""
        return {"success": True, "summary": f"{a.capitalize()}{note}."}
