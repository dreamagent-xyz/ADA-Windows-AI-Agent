"""Transparent, always-on-top window hosting the 3D anime robot (Qt WebEngine + WebChannel bridge)."""

import base64
import json
import logging
import random
import time

from PySide6.QtCore import QObject, QPoint, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..config import ASSISTANT_NAME, AVATAR_WEB_DIR, config

logger = logging.getLogger("antigravity.ui.robot")

WALK_SPEED_PX = 95.0
WANDER_RADIUS = 220


class _Bridge(QObject):
    """Object exposed to JavaScript as `py`; JS calls py.onEvent(type, json)."""

    event = Signal(str, dict)

    @Slot(str, str)
    def onEvent(self, kind: str, data: str) -> None:
        try:
            payload = json.loads(data or "{}")
        except ValueError:
            payload = {}
        self.event.emit(kind, payload if isinstance(payload, dict) else {})


class RobotWindow(QWidget):
    clicked = Signal()
    double_clicked = Signal()
    menu_requested = Signal(QPoint)
    chunk_ended = Signal(str)
    ready = Signal(bool)

    WIDTH, HEIGHT = 210, 230

    def __init__(self):
        flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.NoDropShadowWindowHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle(ASSISTANT_NAME)
        self.resize(self.WIDTH, self.HEIGHT)

        self.view = QWebEngineView(self)
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        self.view.setAttribute(Qt.WA_TranslucentBackground, True)
        self.view.setStyleSheet("background: transparent;")
        page = self.view.page()
        page.setBackgroundColor(Qt.transparent)
        s = page.settings()
        for attr, on in ((QWebEngineSettings.PlaybackRequiresUserGesture, False),
                         (QWebEngineSettings.LocalContentCanAccessFileUrls, True),
                         (QWebEngineSettings.ShowScrollBars, False),
                         (QWebEngineSettings.WebGLEnabled, True),
                         (QWebEngineSettings.Accelerated2dCanvasEnabled, True)):
            s.setAttribute(attr, on)

        self.bridge = _Bridge()
        self.channel = QWebChannel(page)
        self.channel.registerObject("py", self.bridge)
        page.setWebChannel(self.channel)
        self.bridge.event.connect(self._on_event)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)

        self.is_ready = False
        self._failed = False
        self.webgl_ok = False
        self._queue = []
        self._state = "idle"
        self._last_activity = time.monotonic()
        self._walk = None
        self._anchor = QPoint()
        self._save_timer = QTimer(self, singleShot=True, interval=700, timeout=self._save_position)
        self._walk_timer = QTimer(self, interval=16, timeout=self._walk_step)
        self._wander_timer = QTimer(self, interval=4000, timeout=self._maybe_wander)
        self._ready_timeout = QTimer(self, singleShot=True, interval=15000, timeout=self._on_ready_timeout)

        url = QUrl.fromLocalFile(str(AVATAR_WEB_DIR / "index.html"))
        url.setQuery(f"name={ASSISTANT_NAME}&theme={config.avatar_theme}")
        self.view.load(url)
        self._ready_timeout.start()
        self._place()

    # ---------------- placement & dragging ---------------- #

    def _place(self) -> None:
        screen = QGuiApplication.primaryScreen().availableGeometry()
        pos = QPoint(config.avatar_x, config.avatar_y)
        if config.avatar_x < 0 or not any(sc.availableGeometry().contains(pos) for sc in QGuiApplication.screens()):
            pos = QPoint(screen.right() - self.WIDTH - 24, screen.bottom() - self.HEIGHT + 6)
        self.move(pos)
        self._anchor = QPoint(pos)

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if self._walk is None:
            self._save_timer.start()

    def _save_position(self) -> None:
        if self._walk is not None:
            return
        self._anchor = self.pos()
        config.avatar_x, config.avatar_y = self.x(), self.y()
        config.save()

    def _start_drag(self) -> None:
        self.stop_walk()
        handle = self.windowHandle()
        if handle is not None:
            handle.startSystemMove()

    # ---------------- JS bridge ---------------- #

    @Slot(str, dict)
    def _on_event(self, kind: str, data: dict) -> None:
        if kind == "ready":
            self._ready_timeout.stop()
            self.is_ready = True
            self.webgl_ok = bool(data.get("webgl", True))
            for js in self._queue:
                self.view.page().runJavaScript(js)
            self._queue.clear()
            self._wander_timer.start()
            logger.info("Robot view ready")
            self.ready.emit(True)
        elif kind == "error":
            logger.warning(f"Robot view error: {data}")
            if data.get("where") == "init":
                self._on_ready_timeout()
        elif kind == "chunkEnd":
            self.chunk_ended.emit(str(data.get("id", "")))
        elif kind == "click":
            self._last_activity = time.monotonic()
            self.clicked.emit()
        elif kind == "dblclick":
            self.double_clicked.emit()
        elif kind == "dragStart":
            self._start_drag()
        elif kind == "menu":
            self.menu_requested.emit(QPoint(int(data.get("x", 0)), int(data.get("y", 0))))
        elif kind == "walkEnd":
            self._end_walk()

    def _on_ready_timeout(self) -> None:
        self._ready_timeout.stop()
        if not self.is_ready and not self._failed:
            self._failed = True
            logger.error("Robot view did not start (WebGL unavailable?)")
            self.ready.emit(False)

    def call(self, fn: str, *args) -> None:
        js = f"window.ADA && window.ADA.{fn}({', '.join(json.dumps(a) for a in args)});"
        if self.is_ready:
            self.view.page().runJavaScript(js)
        else:
            self._queue.append(js)

    # ---------------- public API ---------------- #

    def set_state(self, state: str, label: str = "") -> None:
        if state != "idle":
            self._last_activity = time.monotonic()
            self.stop_walk()
        self._state = state
        self.call("setState", state, {"label": label} if label else {})

    def caption(self, who: str, text: str, hold_ms: int = 0) -> None:
        self.call("caption", who, text, hold_ms)

    def level(self, value: float) -> None:
        if self.is_ready:
            self.view.page().runJavaScript(f"window.ADA && window.ADA.level({value:.3f});")

    def speak(self, session_id: str, seq: int, pcm: bytes, text: str) -> None:
        self._last_activity = time.monotonic()
        self.call("speak", {"id": session_id, "seq": seq, "pcm": base64.b64encode(pcm).decode("ascii"), "text": text})

    def stop_speaking(self) -> None:
        self.call("stopSpeaking")

    def gesture(self, name: str) -> None:
        self.call("gesture", name)

    def mood(self, expression: str, ms: int = 2000) -> None:
        self.call("mood", expression, ms)

    def set_theme(self, name: str) -> None:
        self.call("setTheme", name)

    def setVisible(self, visible: bool) -> None:
        super().setVisible(visible)
        self.call("setVisible", bool(visible))

    # ---------------- idle wandering ---------------- #

    def _maybe_wander(self) -> None:
        if (not config.avatar_wander or self._walk is not None or self._state != "idle" or not self.isVisible()
                or time.monotonic() - self._last_activity < 25 or random.random() > 0.3):
            return
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        lo = max(screen.left(), self._anchor.x() - WANDER_RADIUS)
        hi = min(screen.right() - self.WIDTH, self._anchor.x() + WANDER_RADIUS)
        if hi - lo < 60:
            return
        target = random.randint(lo, hi)
        dist = target - self.x()
        if abs(dist) < 50:
            return
        ms = int(abs(dist) / WALK_SPEED_PX * 1000)
        self._walk = {"target": target, "x": float(self.x()), "dir": 1 if dist > 0 else -1, "last": time.monotonic()}
        self.call("walk", "right" if dist > 0 else "left", ms)
        self._walk_timer.start()

    def _walk_step(self) -> None:
        w = self._walk
        if w is None:
            self._walk_timer.stop()
            return
        now = time.monotonic()
        w["x"] += w["dir"] * WALK_SPEED_PX * (now - w["last"])
        w["last"] = now
        if (w["dir"] > 0 and w["x"] >= w["target"]) or (w["dir"] < 0 and w["x"] <= w["target"]):
            w["x"] = w["target"]
            self.move(int(w["x"]), self.y())
            self._end_walk()
            return
        self.move(int(w["x"]), self.y())

    def _end_walk(self) -> None:
        if self._walk is not None:
            self._walk = None
            self._walk_timer.stop()
            self.call("stopWalk")
            self._last_activity = time.monotonic()

    def stop_walk(self) -> None:
        if self._walk is not None:
            self._end_walk()
