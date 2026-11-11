"""Windows UI Automation (UIA) Engine.
Provides deep accessibility tree inspection and control manipulation using
native Windows UI Automation (COM IUIAutomation) without screenshots or OCR.
"""

import logging
import time
from typing import Any, Dict, List, Optional, Union
import uiautomation as auto

from .desktop_helper import ensure_interactive_desktop
from .win32_engine import Win32Engine

logger = logging.getLogger("antigravity.uia")


class UIAEngine:
    """High-level Windows UI Automation controller."""

    def __init__(self, win32_engine: Optional[Win32Engine] = None):
        ensure_interactive_desktop()
        self.win32 = win32_engine or Win32Engine()
        auto.SetGlobalSearchTimeout(3.0)

    def get_root_control(self) -> auto.Control:
        ensure_interactive_desktop()
        return auto.GetRootControl()

    def get_window_control(self, hwnd: Optional[int] = None, title: Optional[str] = None) -> Optional[auto.WindowControl]:
        """Gets WindowControl by HWND or title."""
        ensure_interactive_desktop()
        if hwnd:
            try:
                ctrl = auto.ControlFromHandle(hwnd)
                if ctrl:
                    return ctrl
            except Exception as e:
                logger.debug(f"ControlFromHandle failed for HWND {hwnd}: {e}")

        if title:
            win = self.win32.find_window(title)
            if win:
                return auto.ControlFromHandle(win["hwnd"])

        # Active foreground window
        active = self.win32.get_active_window()
        if active:
            return auto.ControlFromHandle(active["hwnd"])

        return None

    def dump_window_elements(
        self,
        hwnd: Optional[int] = None,
        max_depth: int = 5,
        interactive_only: bool = True
    ) -> List[Dict[str, Any]]:
        """Extracts structured accessibility tree of a window without using vision/screenshots."""
        ensure_interactive_desktop()
        win_ctrl = self.get_window_control(hwnd)
        if not win_ctrl:
            return []

        results: List[Dict[str, Any]] = []

        def _traverse(node: auto.Control, current_depth: int):
            if current_depth > max_depth or not node:
                return

            try:
                name = node.Name.strip() if node.Name else ""
                ctrl_type = node.ControlTypeName
                auto_id = node.AutomationId
                cls_name = node.ClassName
                rect = node.BoundingRectangle

                # Interactive filter
                is_interactive = ctrl_type in (
                    "ButtonControl", "EditControl", "MenuItemControl", "CheckBoxControl",
                    "RadioButtonControl", "ComboBoxControl", "TabItemControl", "HyperlinkControl",
                    "ListItemControl", "TreeItemControl", "SplitButtonControl", "ToolBarControl",
                    "DocumentControl", "DataGridControl"
                ) or (node.IsEnabled and bool(name) and ctrl_type not in ("PaneControl", "WindowControl"))

                if not interactive_only or is_interactive:
                    val = ""
                    try:
                        val_pat = node.GetValuePattern()
                        if val_pat:
                            val = val_pat.Value
                    except Exception:
                        pass

                    results.append({
                        "name": name,
                        "control_type": ctrl_type,
                        "automation_id": auto_id,
                        "class_name": cls_name,
                        "value": val,
                        "rect": [rect.left, rect.top, rect.right, rect.bottom] if rect else None,
                        "enabled": node.IsEnabled,
                        "handle": node.NativeWindowHandle,
                    })

                children = node.GetChildren()
                for c in children:
                    _traverse(c, current_depth + 1)
            except Exception as e:
                logger.debug(f"UIA traversal node error: {e}")

        _traverse(win_ctrl, 1)
        return results

    def find_control(
        self,
        query: str,
        hwnd: Optional[int] = None,
        control_type: Optional[str] = None
    ) -> Optional[auto.Control]:
        """Finds matching UIA control by Name or AutomationId."""
        ensure_interactive_desktop()
        win_ctrl = self.get_window_control(hwnd)
        if not win_ctrl:
            win_ctrl = self.get_root_control()

        query_lower = query.lower()

        def _match(node: auto.Control) -> bool:
            try:
                n_name = (node.Name or "").lower()
                n_id = (node.AutomationId or "").lower()
                if control_type and node.ControlTypeName.lower() != control_type.lower():
                    return False
                return query_lower in n_name or query_lower in n_id
            except Exception:
                return False

        # Check walk
        queue = [win_ctrl]
        depth = 0
        while queue and depth < 200:
            cur = queue.pop(0)
            depth += 1
            if _match(cur) and cur != win_ctrl:
                return cur
            try:
                queue.extend(cur.GetChildren())
            except Exception:
                pass

        return None

    def click_control(self, query: str, hwnd: Optional[int] = None) -> bool:
        """Invokes or clicks the targeted UI control."""
        ensure_interactive_desktop()
        ctrl = self.find_control(query, hwnd)
        if not ctrl:
            logger.warning(f"Control '{query}' not found for click")
            return False

        try:
            # 1. Try InvokePattern
            inv_pat = ctrl.GetInvokePattern()
            if inv_pat:
                inv_pat.Invoke()
                time.sleep(0.1)
                return True
        except Exception:
            pass

        try:
            # 2. Try TogglePattern (checkboxes / switches)
            tog_pat = ctrl.GetTogglePattern()
            if tog_pat:
                tog_pat.Toggle()
                return True
        except Exception:
            pass

        try:
            # 3. Try SelectionItemPattern
            sel_pat = ctrl.GetSelectionItemPattern()
            if sel_pat:
                sel_pat.Select()
                return True
        except Exception:
            pass

        # 4. Fallback: Win32 click at bounding rect center
        try:
            rect = ctrl.BoundingRectangle
            if rect and rect.width() > 0 and rect.height() > 0:
                cx = rect.left + rect.width() // 2
                cy = rect.top + rect.height() // 2
                self.win32.mouse_click(cx, cy)
                return True
        except Exception as e:
            logger.warning(f"Failed to click control center: {e}")

        return False

    def set_control_text(self, query: str, text: str, hwnd: Optional[int] = None) -> bool:
        """Sets text content of an Edit or input control."""
        ensure_interactive_desktop()
        ctrl = self.find_control(query, hwnd, control_type="EditControl")
        if not ctrl:
            ctrl = self.find_control(query, hwnd)

        if not ctrl:
            logger.warning(f"Input control '{query}' not found")
            return False

        try:
            val_pat = ctrl.GetValuePattern()
            if val_pat:
                val_pat.SetValue(text)
                return True
        except Exception:
            pass

        # Fallback: Focus and SendKeys
        try:
            ctrl.SetFocus()
            time.sleep(0.05)
            # Select all and replace
            self.win32.press_hotkey("ctrl", "a")
            time.sleep(0.02)
            self.win32.send_keys(text)
            return True
        except Exception as e:
            logger.warning(f"Failed to set control text: {e}")
            return False

    def select_control(self, query: str, hwnd: Optional[int] = None) -> bool:
        """Selects tab item or list item."""
        ensure_interactive_desktop()
        ctrl = self.find_control(query, hwnd)
        if not ctrl:
            return False
        try:
            sel = ctrl.GetSelectionItemPattern()
            if sel:
                sel.Select()
                return True
        except Exception:
            pass
        return self.click_control(query, hwnd)

    def expand_collapse_control(self, query: str, expand: bool = True, hwnd: Optional[int] = None) -> bool:
        """Expands or collapses a tree item, menu, or combo box."""
        ensure_interactive_desktop()
        ctrl = self.find_control(query, hwnd)
        if not ctrl:
            return False
        try:
            exp_pat = ctrl.GetExpandCollapsePattern()
            if exp_pat:
                if expand:
                    exp_pat.Expand()
                else:
                    exp_pat.Collapse()
                return True
        except Exception as e:
            logger.warning(f"Expand/collapse error: {e}")
        return False

    def scroll_control(self, query: Optional[str] = None, direction: str = "down", hwnd: Optional[int] = None) -> bool:
        """Scrolls target element or active window."""
        ensure_interactive_desktop()
        ctrl = self.find_control(query, hwnd) if query else self.get_window_control(hwnd)
        if not ctrl:
            return False
        try:
            scr_pat = ctrl.GetScrollPattern()
            if scr_pat:
                if direction == "down":
                    scr_pat.Scroll(auto.ScrollAmount.NoAmount, auto.ScrollAmount.LargeIncrement)
                elif direction == "up":
                    scr_pat.Scroll(auto.ScrollAmount.NoAmount, auto.ScrollAmount.LargeDecrement)
                return True
        except Exception:
            pass

        # Fallback to mouse scroll
        clicks = -3 if direction == "down" else 3
        self.win32.mouse_scroll(clicks)
        return True

