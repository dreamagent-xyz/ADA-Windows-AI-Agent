"""Modern Floating Assistant Overlay Window in PySide6."""

import logging
from typing import Optional
from PySide6.QtCore import QPoint, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QIcon, QMouseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..ai.models import AVAILABLE_MODELS
from ..config import config
from .styles import DARK_THEME_QSS
from .widgets import ExecutionLogWidget, TaskHistoryWidget, VoiceWaveformWidget

logger = logging.getLogger("antigravity.ui.overlay")


class AssistantOverlay(QMainWindow):
    """Floating, draggable, always-on-top desktop agent overlay."""

    instruction_submitted = Signal(str)
    emergency_stop_clicked = Signal()
    model_changed = Signal(str)
    auth_button_clicked = Signal()
    voice_toggle_clicked = Signal(bool)
    ptt_pressed = Signal()
    ptt_released = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._drag_pos = QPoint()
        self._init_window_flags()
        self._init_ui()
        self.setStyleSheet(DARK_THEME_QSS)

    def _init_window_flags(self) -> None:
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(440, 600)

    def _init_ui(self) -> None:
        # Outer container with rounded corners and drop shadow
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("MainContainer")
        self.central_widget.setStyleSheet("""
            QWidget#MainContainer {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 12px;
            }
        """)

        # Drop shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 8)
        self.central_widget.setGraphicsEffect(shadow)

        self.setCentralWidget(self.central_widget)

        main_layout = QVBoxLayout(self.central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # 1. Header Frame (Draggable)
        header_frame = QFrame(self)
        header_frame.setObjectName("HeaderFrame")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(8, 6, 8, 6)

        title_lbl = QLabel("ADA · Desktop Agent", header_frame)
        title_lbl.setObjectName("AppTitle")
        header_layout.addWidget(title_lbl)

        # Model Selector Dropdown
        self.model_combo = QComboBox(header_frame)
        self.model_combo.addItems(AVAILABLE_MODELS)
        self.model_combo.setCurrentText(config.model)
        self.model_combo.currentTextChanged.connect(self._on_model_change)
        header_layout.addWidget(self.model_combo)

        # Google Account Connection Button
        self.auth_btn = QPushButton("🔑 Google Login", header_frame)
        self.auth_btn.setObjectName("AuthBtn")
        self.auth_btn.setToolTip("Connect your Google Account with Antigravity")
        self.auth_btn.clicked.connect(self.auth_button_clicked.emit)
        self.auth_btn.setStyleSheet("""
            QPushButton#AuthBtn {
                background-color: #1e3a8a;
                color: #93c5fd;
                border: 1px solid #2563eb;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton#AuthBtn:hover {
                background-color: #1d4ed8;
            }
        """)
        header_layout.addWidget(self.auth_btn)

        # Emergency Stop Button
        self.stop_btn = QPushButton("🛑 Stop (Esc)", header_frame)
        self.stop_btn.setObjectName("EmergencyStopBtn")
        self.stop_btn.setToolTip("Immediately stop current task and silence voice")
        self.stop_btn.clicked.connect(self.emergency_stop_clicked.emit)
        header_layout.addWidget(self.stop_btn)

        # Minimize / Hide Button
        min_btn = QPushButton("—", header_frame)
        min_btn.setFixedSize(26, 26)
        min_btn.clicked.connect(self.hide)
        header_layout.addWidget(min_btn)

        main_layout.addWidget(header_frame)

        # 2. Voice Waveform & Status Indicator Bar
        status_frame = QFrame(self)
        status_layout = QHBoxLayout(status_frame)
        status_layout.setContentsMargins(4, 2, 4, 2)

        self.status_badge = QLabel("IDLE", status_frame)
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setProperty("state", "idle")
        status_layout.addWidget(self.status_badge)

        self.waveform = VoiceWaveformWidget(status_frame)
        status_layout.addWidget(self.waveform, 1)

        # Voice Mute Button
        self.voice_btn = QPushButton("🔊", status_frame)
        self.voice_btn.setFixedSize(32, 28)
        self.voice_btn.setCheckable(True)
        self.voice_btn.setChecked(config.voice_enabled)
        self.voice_btn.setToolTip("Toggle Voice Output")
        self.voice_btn.clicked.connect(self._on_voice_toggle)
        status_layout.addWidget(self.voice_btn)

        main_layout.addWidget(status_frame)

        # 3. Central Tabs (Chat, Live Logs, Task History)
        self.tabs = QTabWidget(self)

        # Tab 1: Chat Response View
        self.chat_browser = QTextBrowser(self)
        self.chat_browser.setOpenExternalLinks(True)
        self.chat_browser.setPlaceholderText("ADA's replies will appear here...")
        self.tabs.addTab(self.chat_browser, "Assistant")

        # Tab 2: Execution Logs
        self.log_widget = ExecutionLogWidget(self)
        self.tabs.addTab(self.log_widget, "Live Logs")

        # Tab 3: History
        self.history_widget = TaskHistoryWidget(self)
        self.tabs.addTab(self.history_widget, "History")

        main_layout.addWidget(self.tabs, 1)

        # 4. Prompt Input Frame
        input_frame = QFrame(self)
        input_layout = QHBoxLayout(input_frame)
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setSpacing(8)

        # Mic Push-to-Talk Button
        self.mic_btn = QPushButton("🎙️", input_frame)
        self.mic_btn.setObjectName("MicBtn")
        self.mic_btn.setToolTip("Click to talk (or press Ctrl+0 anywhere)")
        self.mic_btn.clicked.connect(self.ptt_pressed.emit)
        input_layout.addWidget(self.mic_btn)

        # Text input
        self.input_edit = QLineEdit(input_frame)
        self.input_edit.setPlaceholderText("Type a task, or press Ctrl+0 to talk...")
        self.input_edit.returnPressed.connect(self._on_send_click)
        input_layout.addWidget(self.input_edit, 1)

        # Send Button
        self.send_btn = QPushButton("Send", input_frame)
        self.send_btn.setObjectName("SendBtn")
        self.send_btn.clicked.connect(self._on_send_click)
        input_layout.addWidget(self.send_btn)

        main_layout.addWidget(input_frame)

    # ---------------- Dragging Support ---------------- #

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() == Qt.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    # ---------------- UI Event Handlers ---------------- #

    def _on_send_click(self) -> None:
        text = self.input_edit.text().strip()
        if text:
            self.input_edit.clear()
            self.instruction_submitted.emit(text)

    def _on_model_change(self, model_name: str) -> None:
        config.model = model_name
        self.model_changed.emit(model_name)

    def _on_voice_toggle(self) -> None:
        enabled = self.voice_btn.isChecked()
        config.voice_enabled = enabled
        self.voice_btn.setText("🔊" if enabled else "🔇")
        self.voice_toggle_clicked.emit(enabled)

    # ---------------- Public API Methods ---------------- #

    @Slot(str)
    def set_status(self, status: str) -> None:
        """Updates status badge and waveform visualizer."""
        st = status.lower()
        self.status_badge.setText(st.upper())
        self.status_badge.setProperty("state", st)
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)
        self.waveform.set_state(st)

        if st == "listening":
            self.mic_btn.setProperty("active", "true")
        else:
            self.mic_btn.setProperty("active", "false")
        self.mic_btn.style().unpolish(self.mic_btn)
        self.mic_btn.style().polish(self.mic_btn)

    @Slot(str, str)
    def append_chat(self, role: str, text: str) -> None:
        """Appends formatted message to chat view."""
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        if role == "user":
            html = f"""
            <div style='margin-bottom: 8px; text-align: right;'>
                <span style='background-color: #6366f1; color: white; padding: 6px 12px; border-radius: 12px; display: inline-block;'>
                    {escaped}
                </span>
            </div>
            """
        else:
            html = f"""
            <div style='margin-bottom: 8px; text-align: left;'>
                <span style='background-color: #1e293b; color: #f1f5f9; padding: 8px 14px; border-radius: 12px; border: 1px solid #334155; display: inline-block;'>
                    <b>⚡ ADA:</b><br/>{escaped}
                </span>
            </div>
            """
        self.chat_browser.append(html)
        self.chat_browser.verticalScrollBar().setValue(self.chat_browser.verticalScrollBar().maximum())

    @Slot(str, str)
    def append_log(self, category: str, text: str) -> None:
        self.log_widget.append_log(category, text)

    def refresh_history(self, tasks: list) -> None:
        self.history_widget.set_tasks(tasks)

    def update_auth_status(self, email: Optional[str]) -> None:
        """Updates the header Google account button text, color, and tooltip."""
        if email and email.strip():
            short = email.split("@")[0]
            self.auth_btn.setText(f"🟢 {short}")
            self.auth_btn.setToolTip(f"Connected: {email}\nClick to manage Google account")
            self.auth_btn.setStyleSheet("""
                QPushButton#AuthBtn {
                    background-color: #064e3b;
                    color: #6ee7b7;
                    border: 1px solid #059669;
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: 600;
                }
                QPushButton#AuthBtn:hover {
                    background-color: #047857;
                }
            """)
        else:
            self.auth_btn.setText("🔑 Google Login")
            self.auth_btn.setToolTip("Click to connect Google account with Antigravity")
            self.auth_btn.setStyleSheet("""
                QPushButton#AuthBtn {
                    background-color: #1e3a8a;
                    color: #93c5fd;
                    border: 1px solid #2563eb;
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: 600;
                }
                QPushButton#AuthBtn:hover {
                    background-color: #1d4ed8;
                }
            """)

