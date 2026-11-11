"""Visual Screen Control and Native Windows OCR Engine.
Provides DPI-aware screen/window capture, native Windows OCR text recognition,
coordinate mapping, and real visual mouse manipulation (clicks, double-clicks,
scrolling, and drag-and-drop).
"""

import asyncio
import base64
import ctypes
from ctypes import wintypes
import io
import logging
import os
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

import win32api
import win32con
import win32gui
from PIL import Image

# Ensure DPI Awareness
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware V2
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from .desktop_helper import ensure_interactive_desktop
from .win32_engine import Win32Engine

logger = logging.getLogger("antigravity.visual")


class VisualEngine:
    """Manages visual capture, OCR, and coordinate-based mouse interactions."""

    def __init__(self, win32: Optional[Win32Engine] = None):
        self.win32 = win32 or Win32Engine()
        self._user32 = ctypes.windll.user32

    # ---------------- Screenshot Capture ---------------- #

    def capture_screen(
        self,
        bounding_box: Optional[Tuple[int, int, int, int]] = None,
        hwnd: Optional[int] = None,
        max_dimension: Optional[int] = None,
    ) -> Image.Image:
        """Captures a screenshot of the entire desktop, a window, or a bounding box.
        
        Returns a PIL Image in RGB format with true DPI scaling.
        """
        ensure_interactive_desktop()
        
        # 1. Capture specific window if requested
        if hwnd and win32gui.IsWindow(hwnd):
            rect = win32gui.GetWindowRect(hwnd)
            w = max(1, rect[2] - rect[0])
            h = max(1, rect[3] - rect[1])
            
            try:
                import win32ui
                hwnd_dc = win32gui.GetWindowDC(hwnd)
                mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
                save_dc = mfc_dc.CreateCompatibleDC()
                save_bmp = win32ui.CreateBitmap()
                save_bmp.CreateCompatibleBitmap(mfc_dc, w, h)
                save_dc.SelectObject(save_bmp)
                
                # PW_RENDERFULLCONTENT = 2
                res = self._user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
                bmpinfo = save_bmp.GetInfo()
                bmpstr = save_bmp.GetBitmapBits(True)
                img = Image.frombuffer("RGB", (bmpinfo["bmWidth"], bmpinfo["bmHeight"]), bmpstr, "raw", "BGRX", 0, 1)
                
                win32gui.DeleteObject(save_bmp.GetHandle())
                save_dc.DeleteDC()
                mfc_dc.DeleteDC()
                win32gui.ReleaseDC(hwnd, hwnd_dc)
                
                if bounding_box:
                    img = img.crop(bounding_box)
                if max_dimension and max(img.size) > max_dimension:
                    img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
                return img
            except Exception as e:
                logger.warning(f"PrintWindow capture failed for HWND {hwnd}: {e}. Falling back to screen capture.")

        # 2. Desktop capture via PySide6 (robust across DPI & multi-monitors)
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtCore import QBuffer, QIODevice

            _ = QApplication.instance() or QApplication(sys.argv)
            screen = QGuiApplication.primaryScreen()
            if screen:
                pix = screen.grabWindow(0)
                buf = QBuffer()
                buf.open(QIODevice.WriteOnly)
                pix.save(buf, "PNG")
                png_data = buf.data().data()
                buf.close()
                img = Image.open(io.BytesIO(png_data))
                
                if bounding_box:
                    img = img.crop(bounding_box)
                if max_dimension and max(img.size) > max_dimension:
                    img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
                return img
        except Exception as e:
            logger.warning(f"PySide6 screen grab failed: {e}. Falling back to GDI capture.")

        # 3. Fallback Desktop GDI capture
        try:
            import win32ui
            desktop_hwnd = win32gui.GetDesktopWindow()
            rect = win32gui.GetWindowRect(desktop_hwnd)
            w = max(1, rect[2] - rect[0])
            h = max(1, rect[3] - rect[1])
            desktop_dc = win32gui.GetWindowDC(desktop_hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(desktop_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            save_bmp = win32ui.CreateBitmap()
            save_bmp.CreateCompatibleBitmap(mfc_dc, w, h)
            save_dc.SelectObject(save_bmp)

            self._user32.PrintWindow(desktop_hwnd, save_dc.GetSafeHdc(), 2)
            bmpinfo = save_bmp.GetInfo()
            bmpstr = save_bmp.GetBitmapBits(True)
            img = Image.frombuffer("RGB", (bmpinfo["bmWidth"], bmpinfo["bmHeight"]), bmpstr, "raw", "BGRX", 0, 1)

            win32gui.DeleteObject(save_bmp.GetHandle())
            save_dc.DeleteDC()
            mfc_dc.DeleteDC()
            win32gui.ReleaseDC(desktop_hwnd, desktop_dc)

            if bounding_box:
                img = img.crop(bounding_box)
            if max_dimension and max(img.size) > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            return img
        except Exception as e:
            logger.error(f"All screen capture methods failed: {e}")
            # Return blank image rather than crashing
            return Image.new("RGB", (1920, 1080), color=(0, 0, 0))

    def capture_screenshot_data(
        self,
        bounding_box: Optional[Tuple[int, int, int, int]] = None,
        hwnd: Optional[int] = None,
        save_path: Optional[str] = None,
        format: str = "PNG"
    ) -> Dict[str, Any]:
        """Captures screen and returns metadata, dimensions, and base64 encoded image."""
        img = self.capture_screen(bounding_box=bounding_box, hwnd=hwnd)
        w, h = img.size

        buf = io.BytesIO()
        img.save(buf, format=format)
        img_bytes = buf.getvalue()
        b64_str = base64.b64encode(img_bytes).decode("ascii")

        saved_file = ""
        if save_path:
            img.save(save_path)
            saved_file = save_path
        else:
            tmp_path = os.path.join(tempfile.gettempdir(), f"ada_screenshot_{int(time.time()*1000)}.{format.lower()}")
            img.save(tmp_path)
            saved_file = tmp_path

        return {
            "success": True,
            "width": w,
            "height": h,
            "file_path": saved_file,
            "base64_length": len(b64_str),
            "mime_type": f"image/{format.lower()}",
            "base64_data": b64_str
        }

    # ---------------- Windows OCR Engine ---------------- #

    async def _run_winocr_async(self, img: Image.Image) -> List[Dict[str, Any]]:
        """Asynchronously runs Windows Media OCR on PIL image."""
        try:
            import winocr
            res = await winocr.recognize_pil(img, "en")
            elements = []
            for line in res.lines:
                for word in line.words:
                    r = word.bounding_rect
                    center_x = int(r.x + (r.width / 2.0))
                    center_y = int(r.y + (r.height / 2.0))
                    elements.append({
                        "text": word.text,
                        "x": int(r.x),
                        "y": int(r.y),
                        "width": int(r.width),
                        "height": int(r.height),
                        "center_x": center_x,
                        "center_y": center_y,
                    })
            return elements
        except Exception as e:
            logger.warning(f"Windows OCR async failed: {e}")
            return []

    def ocr_screen(
        self,
        img: Optional[Image.Image] = None,
        hwnd: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Performs local Windows OCR on screen or given image."""
        target_img = img or self.capture_screen(hwnd=hwnd)
        try:
            loop = asyncio.new_event_loop()
            words = loop.run_until_complete(self._run_winocr_async(target_img))
            loop.close()
            return words
        except Exception as e:
            logger.error(f"OCR execution failed: {e}")
            return []

    def find_text_on_screen(
        self,
        query: str,
        hwnd: Optional[int] = None,
        img: Optional[Image.Image] = None,
        fuzzy: bool = True
    ) -> List[Dict[str, Any]]:
        """Finds on-screen text matching query via OCR and returns bounding boxes and click centers."""
        if not query or not query.strip():
            return []

        words = self.ocr_screen(img=img, hwnd=hwnd)
        query_clean = query.strip().lower()
        results: List[Dict[str, Any]] = []

        # 1. Exact or substring match in single word
        for w in words:
            word_text = w["text"].lower()
            if query_clean == word_text or query_clean in word_text:
                results.append({
                    "matched_text": w["text"],
                    "query": query,
                    "center_x": w["center_x"],
                    "center_y": w["center_y"],
                    "bbox": [w["x"], w["y"], w["width"], w["height"]],
                    "score": 1.0 if query_clean == word_text else 0.8
                })

        # 2. Multi-word phrase search across adjacent words
        if not results and " " in query_clean:
            query_tokens = query_clean.split()
            n_tokens = len(query_tokens)
            for i in range(len(words) - n_tokens + 1):
                slice_words = words[i:i + n_tokens]
                slice_text = " ".join([w["text"].lower() for w in slice_words])
                if query_clean in slice_text or all(tok in slice_text for tok in query_tokens):
                    min_x = min(w["x"] for w in slice_words)
                    min_y = min(w["y"] for w in slice_words)
                    max_x = max(w["x"] + w["width"] for w in slice_words)
                    max_y = max(w["y"] + w["height"] for w in slice_words)
                    results.append({
                        "matched_text": slice_text,
                        "query": query,
                        "center_x": (min_x + max_x) // 2,
                        "center_y": (min_y + max_y) // 2,
                        "bbox": [min_x, min_y, max_x - min_x, max_y - min_y],
                        "score": 0.9
                    })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results

    # ---------------- Mouse Visual Actions ---------------- #

    def mouse_drag(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.3,
        steps: int = 15
    ) -> bool:
        """Performs smooth drag-and-drop from (start_x, start_y) to (end_x, end_y)."""
        return self.win32.mouse_drag(start_x, start_y, end_x, end_y, duration=duration, steps=steps)

    def click_coordinates(
        self,
        x: int,
        y: int,
        button: str = "left",
        double_click: bool = False
    ) -> Dict[str, Any]:
        """Clicks or double clicks at exact physical coordinates (x, y)."""
        if double_click:
            self.win32.mouse_double_click(x, y)
        else:
            self.win32.mouse_click(x, y, button=button)
        return {"success": True, "x": x, "y": y, "button": button, "double_click": double_click}

    def find_and_click_visual(
        self,
        query: str,
        hwnd: Optional[int] = None,
        button: str = "left",
        double_click: bool = False
    ) -> Dict[str, Any]:
        """Finds element on screen visually via OCR and clicks its center."""
        matches = self.find_text_on_screen(query, hwnd=hwnd)
        if not matches:
            return {
                "success": False,
                "error": f"Visual element '{query}' not found on screen."
            }

        best = matches[0]
        x = best["center_x"]
        y = best["center_y"]

        if double_click:
            self.win32.mouse_double_click(x, y)
        else:
            self.win32.mouse_click(x, y, button=button)

        return {
            "success": True,
            "query": query,
            "matched_text": best["matched_text"],
            "clicked_at": {"x": x, "y": y},
            "double_click": double_click
        }
