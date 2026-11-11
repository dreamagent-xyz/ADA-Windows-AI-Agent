"""Tool registry: JSON-schema tool definitions + dispatch to native Windows engines.
Heavy engines (UI Automation, OCR/vision) load lazily on first use to keep startup instant."""

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from .app_launcher import AppLauncher
from .filesystem import FilesystemEngine
from .shell_engine import ShellEngine
from .skills import Skills
from .win32_engine import Win32Engine

logger = logging.getLogger("antigravity.tools")

FINAL_STEP = {"type": "boolean", "description": "true if this call completes the user's whole request"}


def _obj(props: Dict[str, Any], required: Optional[List[str]] = None) -> Dict[str, Any]:
    return {"type": "object", "properties": props, "required": required or []}


def _s(desc: str, **extra) -> Dict[str, Any]:
    return {"type": "string", "description": desc, **extra}


def _i(desc: str) -> Dict[str, Any]:
    return {"type": "integer", "description": desc}


class ToolRegistry:
    """Manages available OS automation tools and schemas."""

    def __init__(self, win32: Optional[Win32Engine] = None, shell: Optional[ShellEngine] = None,
                 fs: Optional[FilesystemEngine] = None, launcher: Optional[AppLauncher] = None, **_ignored):
        self.win32 = win32 or Win32Engine()
        self.shell = shell or ShellEngine()
        self.fs = fs or FilesystemEngine()
        self.launcher = launcher or AppLauncher()
        self._uia = None
        self._visual = None
        self.skills = Skills(self.win32, self.launcher, lambda: self.uia)
        self._tools: Dict[str, Callable[..., Any]] = {}
        self._schemas: List[Dict[str, Any]] = []
        self.final_capable = set()
        self._register_all_tools()

    @property
    def uia(self):
        if self._uia is None:
            from .uia_engine import UIAEngine
            self._uia = UIAEngine(self.win32)
        return self._uia

    @property
    def visual(self):
        if self._visual is None:
            from .visual_engine import VisualEngine
            self._visual = VisualEngine(self.win32)
        return self._visual

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        return self._schemas

    def function_declarations(self) -> List[Dict[str, Any]]:
        return [t["function"] for t in self._schemas]

    def execute_tool(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name not in self._tools:
            return {"success": False, "error": f"Tool '{tool_name}' is not registered."}
        args = dict(args or {})
        args.pop("is_final_step", None)
        started = time.perf_counter()
        try:
            res = self._tools[tool_name](**args)
            if isinstance(res, dict) and "success" in res:
                out = res
            elif res is False:
                out = {"success": False, "error": f"{tool_name} could not complete."}
            else:
                out = {"success": True, "result": res}
        except TypeError as e:
            out = {"success": False, "error": f"Invalid arguments for '{tool_name}': {e}"}
        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {e}")
            out = {"success": False, "error": str(e)}
        logger.info(f"tool {tool_name} done in {(time.perf_counter() - started) * 1000:.0f} ms")
        return out

    def _reg(self, name: str, description: str, parameters: Dict[str, Any], handler: Callable[..., Any],
             final: bool = False) -> None:
        if final:
            parameters = dict(parameters)
            parameters["properties"] = {**parameters["properties"], "is_final_step": FINAL_STEP}
            self.final_capable.add(name)
        self._tools[name] = handler
        self._schemas.append({"type": "function", "function": {"name": name, "description": description, "parameters": parameters}})

    def _register_all_tools(self) -> None:
        sk = self.skills
        # One-shot skills (fastest path)
        self._reg("whatsapp_send_message", "Send a WhatsApp message to a contact or phone number in one step (opens WhatsApp, finds the chat, types and sends).",
                  _obj({"contact": _s("Contact/group name as saved, in English letters, or a phone number"), "message": _s("Message text")}, ["contact", "message"]),
                  sk.whatsapp_send_message, final=True)
        self._reg("whatsapp_open_chat", "Open a WhatsApp chat with a contact.",
                  _obj({"contact": _s("Contact/group name")}, ["contact"]), sk.whatsapp_open_chat, final=True)
        self._reg("launch_application", "Open an app by friendly name (e.g. 'whatsapp', 'chrome', 'notepad', 'spotify', 'settings', 'vlc') or path.",
                  _obj({"app_name": _s("App name or path"), "args": _s("Optional arguments or URL")}, ["app_name"]),
                  self._launch_app_handler, final=True)
        self._reg("open_url", "Open a website or URL in the default browser.", _obj({"url": _s("URL or domain")}, ["url"]), sk.open_url, final=True)
        self._reg("web_search", "Search the web and show results in the browser.",
                  _obj({"query": _s("Search text"), "site": _s("google|youtube|bing|amazon|flipkart|maps|wikipedia")}, ["query"]),
                  sk.web_search, final=True)
        self._reg("play_youtube", "Find a song/video on YouTube and start playing it immediately.",
                  _obj({"query": _s("What to play")}, ["query"]), sk.play_youtube, final=True)
        self._reg("media_control", "Control media/volume: play, pause, next, previous, stop, volume_up, volume_down, mute.",
                  _obj({"action": _s("Media action"), "steps": _i("Volume steps (2% each), default 5")}, ["action"]),
                  sk.media_control, final=True)
        self._reg("set_volume", "Set the system volume to a percentage.", _obj({"percent": _i("0-100")}, ["percent"]), sk.set_volume, final=True)
        self._reg("system_status", "Current date, time, battery, CPU, memory, uptime and free disk space.", _obj({}), sk.system_status)
        self._reg("power_action", "Power actions: lock, sleep, shutdown, restart, signout, cancel (cancels a pending shutdown).",
                  _obj({"action": _s("lock|sleep|shutdown|restart|signout|cancel")}, ["action"]), sk.power_action, final=True)
        self._reg("search_apps", "Search installed apps by name (to find the exact app name).", _obj({"query": _s("Part of the app name")}, ["query"]),
                  self.launcher.search_apps)

        # Windows
        self._reg("get_active_window", "Info about the focused window.", _obj({}), self.win32.get_active_window)
        self._reg("list_open_windows", "List visible open windows (title, hwnd, pid).", _obj({}), self._list_windows_handler)
        self._reg("window_action", "Focus, minimize, maximize, restore or close a window by title keyword or hwnd.",
                  _obj({"action": _s("focus|minimize|maximize|restore|close"), "title": _s("Title keyword"), "hwnd": _i("Exact window handle")}, ["action"]),
                  self._window_action_handler, final=True)

        # UI automation / input
        self._reg("inspect_window_ui", "List interactive controls (buttons, inputs, menus) of the active or given window via UI Automation.",
                  _obj({"hwnd": _i("Optional window handle"), "max_depth": _i("Tree depth, default 5")}), self._inspect_ui_handler)
        self._reg("click_ui_element", "Click a button/link/control by its visible name. Uses UI Automation, falls back to on-screen text recognition.",
                  _obj({"query": _s("Visible name or AutomationId"), "hwnd": _i("Optional window handle"), "double_click": {"type": "boolean"}}, ["query"]),
                  self._hybrid_click_handler)
        self._reg("set_ui_element_text", "Put text into an input/search box found by its name.",
                  _obj({"query": _s("Name of the input"), "text": _s("Text"), "hwnd": _i("Optional window handle")}, ["query", "text"]),
                  lambda query, text, hwnd=None: self.uia.set_control_text(query, text, hwnd=hwnd))
        self._reg("type_text", "Type text into the focused control (Unicode, any language).", _obj({"text": _s("Text to type")}, ["text"]), self.win32.send_keys)
        self._reg("press_hotkey", "Press keys together, e.g. ['ctrl','c'], ['win','r'], ['alt','tab'], ['enter'].",
                  _obj({"keys": {"type": "array", "items": {"type": "string"}, "description": "Key names"}}, ["keys"]), self._press_hotkey_handler)
        self._reg("mouse_click", "Click at screen coordinates.",
                  _obj({"x": _i("X"), "y": _i("Y"), "button": _s("left|right|middle"), "double_click": {"type": "boolean"}}, ["x", "y"]),
                  self._click_coordinates_handler)
        self._reg("mouse_scroll", "Scroll the mouse wheel (positive = up).", _obj({"clicks": _i("Wheel clicks")}, ["clicks"]), self.win32.mouse_scroll)
        self._reg("mouse_drag_and_drop", "Drag from one point and drop at another.",
                  _obj({"start_x": _i("X1"), "start_y": _i("Y1"), "end_x": _i("X2"), "end_y": _i("Y2")}, ["start_x", "start_y", "end_x", "end_y"]),
                  self._drag_and_drop_handler)
        self._reg("find_element_visually", "Find text on screen with OCR and return its coordinates.",
                  _obj({"query": _s("Text to find"), "hwnd": _i("Optional window handle")}, ["query"]), self._find_element_visually_handler)
        self._reg("capture_screenshot", "Save a screenshot of the screen or a window to a file.",
                  _obj({"hwnd": _i("Optional window handle"), "save_path": _s("Optional file path")}), self._capture_screenshot_handler, final=True)

        # Clipboard
        self._reg("get_clipboard_text", "Read clipboard text.", _obj({}), self.win32.get_clipboard_text)
        self._reg("set_clipboard_text", "Set clipboard text.", _obj({"text": _s("Text")}, ["text"]), self.win32.set_clipboard_text)

        # Shell + files
        self._reg("execute_powershell", "Run a PowerShell command and get stdout/stderr. Use for system queries, settings, file ops and anything without a dedicated tool.",
                  _obj({"command": _s("PowerShell command"), "cwd": _s("Working directory"), "timeout": {"type": "number", "description": "Seconds, default 30"}}, ["command"]),
                  self.shell.run_powershell)
        self._reg("read_file", "Read a text file.", _obj({"path": _s("File path")}, ["path"]), self.fs.read_file)
        self._reg("write_file", "Write or append text to a file.",
                  _obj({"path": _s("File path"), "content": _s("Text"), "append": {"type": "boolean"}}, ["path", "content"]), self.fs.write_file, final=True)
        self._reg("list_directory", "List a folder.", _obj({"path": _s("Folder path"), "recursive": {"type": "boolean"}}), self.fs.list_dir)
        self._reg("search_files", "Find files by wildcard pattern.", _obj({"pattern": _s("e.g. *.pdf"), "root_dir": _s("Folder to search")}, ["pattern"]), self.fs.search_files)
        self._reg("open_file_with_default_app", "Open a file or folder with its default app.", _obj({"path": _s("Path")}, ["path"]), self.fs.open_with_default, final=True)

    # ---------------- handlers ---------------- #

    def _list_windows_handler(self) -> List[Dict[str, Any]]:
        wins = [w for w in self.win32.enum_windows() if w.get("visible")]
        return [{"hwnd": w["hwnd"], "title": w["title"], "pid": w["pid"]} for w in wins[:40]]

    def _resolve_hwnd(self, title: Optional[str], hwnd: Optional[int]) -> Optional[int]:
        if hwnd:
            return hwnd
        if title:
            win = self.win32.find_window(title)
            return win["hwnd"] if win else None
        active = self.win32.get_active_window()
        return active["hwnd"] if active else None

    def _window_action_handler(self, action: str, title: Optional[str] = None, hwnd: Optional[int] = None, is_final_step: bool = False) -> Dict[str, Any]:
        h = self._resolve_hwnd(title, hwnd)
        if not h:
            return {"success": False, "error": f"No window matching '{title}'."}
        fn = {"focus": self.win32.focus_window, "minimize": self.win32.minimize_window, "maximize": self.win32.maximize_window,
              "restore": self.win32.restore_window, "close": self.win32.close_window}.get(action.lower())
        if not fn:
            return {"success": False, "error": f"Unknown action '{action}'."}
        ok = fn(h)
        return {"success": bool(ok), "hwnd": h, "summary": f"Done, {action}d the window." if ok else ""}

    def _inspect_ui_handler(self, hwnd: Optional[int] = None, max_depth: int = 5) -> Dict[str, Any]:
        elements = self.uia.dump_window_elements(hwnd=hwnd, max_depth=max_depth, interactive_only=True)
        slim = [{k: e[k] for k in ("name", "control_type", "automation_id", "rect") if e.get(k)} for e in elements[:120]]
        return {"success": True, "count": len(elements), "elements": slim}

    def _press_hotkey_handler(self, keys: List[str]) -> Dict[str, Any]:
        self.win32.press_hotkey(*keys)
        return {"success": True, "pressed": keys}

    def _launch_app_handler(self, app_name: str, args: str = "", is_final_step: bool = False) -> Dict[str, Any]:
        res = self.launcher.launch_app(app_name, args)
        if res.get("success"):
            res["summary"] = f"Opened {app_name}."
        return res

    def _hybrid_click_handler(self, query: str, hwnd: Optional[int] = None, double_click: bool = False) -> Dict[str, Any]:
        if self.uia.click_control(query, hwnd=hwnd):
            return {"success": True, "method": "native_uia", "message": f"Clicked '{query}'."}
        vis = self.visual.find_and_click_visual(query, hwnd=hwnd, double_click=double_click)
        if vis.get("success"):
            return {"success": True, "method": "visual_ocr", "message": f"Clicked '{query}' (visual).", "details": vis}
        return {"success": False, "error": f"Could not find '{query}' on screen.", "visual_error": vis.get("error")}

    def _capture_screenshot_handler(self, hwnd: Optional[int] = None, save_path: Optional[str] = None, is_final_step: bool = False) -> Dict[str, Any]:
        res = self.visual.capture_screenshot_data(hwnd=hwnd, save_path=save_path)
        return {"success": res["success"], "width": res["width"], "height": res["height"], "file_path": res["file_path"],
                "summary": f"Screenshot saved to {res['file_path']}."}

    def _find_element_visually_handler(self, query: str, hwnd: Optional[int] = None) -> Dict[str, Any]:
        matches = self.visual.find_text_on_screen(query, hwnd=hwnd)
        return {"success": bool(matches), "count": len(matches), "matches": matches[:5]}

    def _click_coordinates_handler(self, x: int, y: int, button: str = "left", double_click: bool = False) -> Dict[str, Any]:
        if double_click:
            self.win32.mouse_double_click(x, y)
        else:
            self.win32.mouse_click(x, y, button=button)
        return {"success": True, "x": x, "y": y}

    def _drag_and_drop_handler(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: float = 0.3) -> Dict[str, Any]:
        ok = self.win32.mouse_drag(start_x, start_y, end_x, end_y, duration=duration)
        return {"success": ok}
