"""Custom PySide6 Widgets: Voice Waveform, Execution Logs, Task History, and Confirmation Dialog."""

import math
import random
from typing import Any, Dict, List, Optional
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


class VoiceWaveformWidget(QWidget):
    """Dynamic animated waveform visualizer for voice status."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setMinimumWidth(160)
        self._bars = 16
        self._heights = [4.0] * self._bars
        self._state = "idle"  # idle, listening, thinking, speaking
        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_animation)
        self._timer.start(50)  # 20 FPS

    def set_state(self, state: str) -> None:
        self._state = state.lower()
        self.update()

    def _update_animation(self) -> None:
        self._phase += 0.2
        if self._state == "idle":
            self._heights = [4.0 + math.sin(self._phase + i * 0.4) * 1.5 for i in range(self._bars)]
        elif self._state == "listening":
            self._heights = [6.0 + abs(math.sin(self._phase * 1.5 + i * 0.5)) * 18.0 for i in range(self._bars)]
        elif self._state == "thinking":
            self._heights = [5.0 + math.sin(self._phase * 2.0 + i * 0.8) * 8.0 for i in range(self._bars)]
        elif self._state == "speaking":
            self._heights = [8.0 + abs(math.sin(self._phase * 1.8 + i * 0.6)) * 22.0 for i in range(self._bars)]
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        bar_w = 4.0
        gap = (w - (self._bars * bar_w)) / (self._bars + 1)

        # Color based on state
        if self._state == "listening":
            color = QColor("#10b981")  # Emerald green
        elif self._state == "thinking":
            color = QColor("#6366f1")  # Indigo
        elif self._state == "speaking":
            color = QColor("#06b6d4")  # Cyan
        elif self._state == "executing":
            color = QColor("#eab308")  # Amber
        else:
            color = QColor("#475569")  # Slate

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))

        cy = h / 2.0
        for i, bar_h in enumerate(self._heights):
            x = gap + i * (bar_w + gap)
            y = cy - (bar_h / 2.0)
            painter.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 2.0, 2.0)


class ExecutionLogWidget(QWidget):
    """Real-time log viewer for thoughts, tools, arguments, and return values."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        layout.addWidget(self.browser)

    def append_log(self, category: str, text: str) -> None:
        """Appends formatted HTML entry."""
        color_map = {
            "info": "#38bdf8",       # Sky blue
            "thought": "#a78bfa",    # Purple
            "tool": "#fde047",       # Yellow
            "tool_result": "#34d399",# Emerald
            "warning": "#fb923c",    # Orange
            "danger": "#f87171",     # Red
        }
        color = color_map.get(category, "#94a3b8")
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        html = f"<div style='margin-bottom: 4px;'><b style='color: {color};'>[{category.upper()}]</b> <span style='color: #e2e8f0;'>{escaped}</span></div>"
        self.browser.append(html)
        self.browser.verticalScrollBar().setValue(self.browser.verticalScrollBar().maximum())

    def clear(self) -> None:
        self.browser.clear()


class TaskHistoryWidget(QWidget):
    """Displays past tasks and outcomes."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.list_widget = QListWidget(self)
        layout.addWidget(self.list_widget)

    def set_tasks(self, tasks: List[Dict[str, Any]]) -> None:
        self.list_widget.clear()
        for t in tasks:
            status = t.get("status", "unknown").upper()
            goal = t.get("goal", "")
            item_text = f"[{status}] {goal}"
            item = QListWidgetItem(item_text)
            if status == "COMPLETED":
                item.setForeground(QColor("#34d399"))
            elif status == "FAILED":
                item.setForeground(QColor("#f87171"))
            elif status == "CANCELLED":
                item.setForeground(QColor("#fb923c"))
            else:
                item.setForeground(QColor("#a5b4fc"))
            self.list_widget.addItem(item)


class ConfirmationDialog(QDialog):
    """Explicit security confirmation prompt before executing sensitive operations."""

    def __init__(self, tool_name: str, args: Dict[str, Any], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Security Confirmation Required")
        self.setFixedSize(450, 240)
        self.setStyleSheet("""
            QDialog { background-color: #0f172a; color: #f8fafc; }
            QLabel { color: #f8fafc; }
            QPushButton { padding: 6px 14px; border-radius: 6px; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title_lbl = QLabel(f"⚠️ Confirm Action: <b>{tool_name}</b>", self)
        title_lbl.setStyleSheet("font-size: 14px; color: #fbbf24;")
        layout.addWidget(title_lbl)

        desc_lbl = QLabel("The agent has requested to execute a sensitive system action:", self)
        layout.addWidget(desc_lbl)

        args_box = QTextBrowser(self)
        args_box.setStyleSheet("background-color: #1e293b; color: #cbd5e1; border: 1px solid #334155; border-radius: 6px; padding: 6px;")
        args_box.setPlainText(str(args))
        args_box.setFixedHeight(80)
        layout.addWidget(args_box)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        btn_box.button(QDialogButtonBox.Ok).setText("Authorize")
        btn_box.button(QDialogButtonBox.Ok).setStyleSheet("background-color: #dc2626; color: white; font-weight: bold;")
        btn_box.button(QDialogButtonBox.Cancel).setText("Block")
        btn_box.button(QDialogButtonBox.Cancel).setStyleSheet("background-color: #334155; color: white;")
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

