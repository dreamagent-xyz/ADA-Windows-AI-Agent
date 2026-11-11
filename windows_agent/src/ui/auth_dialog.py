"""Google Account Authentication and Token Management Dialog."""

import logging
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..ai.token_manager import TokenManager

logger = logging.getLogger("antigravity.ui.auth")


class GoogleAuthDialog(QDialog):
    """Modern modal dialog to connect, refresh, or manage Google Account authentication."""

    account_changed = Signal(str)
    _login_result = Signal(bool, str, str)

    def __init__(self, token_manager: TokenManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.token_manager = token_manager
        self.setWindowTitle("Google Account Connection")
        self.setFixedSize(440, 360)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self._init_ui()
        self._refresh_status()
        self._login_result.connect(self._on_login_result)

    def _init_ui(self) -> None:
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
            }
            QFrame#StatusCard {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 12px;
            }
            QLabel {
                color: #e2e8f0;
            }
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 8px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #475569;
            }
            QPushButton#PrimaryBtn {
                background-color: #2563eb;
                border: 1px solid #3b82f6;
            }
            QPushButton#PrimaryBtn:hover {
                background-color: #1d4ed8;
            }
            QPushButton#DangerBtn {
                background-color: #7f1d1d;
                border: 1px solid #991b1b;
            }
            QPushButton#DangerBtn:hover {
                background-color: #991b1b;
            }
            QLineEdit {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 6px 10px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Title
        title_lbl = QLabel("Connect Google Account with Antigravity", self)
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        title_lbl.setFont(title_font)
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(
            "Connect your Google account to enable autonomous desktop control, cloud code models, and native Windows integration.",
            self
        )
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(desc_lbl)

        # Status Card
        status_card = QFrame(self)
        status_card.setObjectName("StatusCard")
        card_layout = QVBoxLayout(status_card)
        card_layout.setSpacing(6)

        self.account_lbl = QLabel("Account: Checking...", status_card)
        self.account_lbl.setStyleSheet("font-weight: bold; font-size: 13px;")
        card_layout.addWidget(self.account_lbl)

        self.token_status_lbl = QLabel("Status: Unknown", status_card)
        self.token_status_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        card_layout.addWidget(self.token_status_lbl)

        layout.addWidget(status_card)

        # Main Action: Browser Login
        self.login_btn = QPushButton("🌐 Sign in with Google (Browser)", self)
        self.login_btn.setObjectName("PrimaryBtn")
        self.login_btn.clicked.connect(self._on_browser_login)
        layout.addWidget(self.login_btn)

        # Secondary Actions
        btn_row = QHBoxLayout()
        self.refresh_btn = QPushButton("🔄 Refresh Token", self)
        self.refresh_btn.clicked.connect(self._on_refresh_token)
        btn_row.addWidget(self.refresh_btn)

        self.disconnect_btn = QPushButton("🚪 Disconnect", self)
        self.disconnect_btn.setObjectName("DangerBtn")
        self.disconnect_btn.clicked.connect(self._on_disconnect)
        btn_row.addWidget(self.disconnect_btn)
        layout.addLayout(btn_row)

        layout.addStretch()

        # Close button
        close_btn = QPushButton("Done", self)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def _refresh_status(self) -> None:
        email = self.token_manager.user_email
        has_token = bool(self.token_manager.access_token)
        
        if has_token and email:
            self.account_lbl.setText(f"🟢 Connected: {email}")
            self.account_lbl.setStyleSheet("color: #4ade80; font-weight: bold; font-size: 13px;")
            self.token_status_lbl.setText("Token Status: Active (Auto-refresh enabled)")
            self.login_btn.setText("🔄 Switch / Re-authenticate Google Account")
            self.disconnect_btn.setEnabled(True)
        elif has_token:
            self.account_lbl.setText("🟢 Connected: Authenticated User")
            self.account_lbl.setStyleSheet("color: #4ade80; font-weight: bold; font-size: 13px;")
            self.token_status_lbl.setText("Token Status: Active (Auto-refresh enabled)")
            self.login_btn.setText("🔄 Switch / Re-authenticate Google Account")
            self.disconnect_btn.setEnabled(True)
        else:
            self.account_lbl.setText("⚪ Not Connected")
            self.account_lbl.setStyleSheet("color: #f87171; font-weight: bold; font-size: 13px;")
            self.token_status_lbl.setText("Please sign in with your Google account to activate Antigravity.")
            self.login_btn.setText("🌐 Sign in with Google (Browser)")
            self.disconnect_btn.setEnabled(False)

    def _on_browser_login(self) -> None:
        self.token_status_lbl.setText("Opening default browser for Google OAuth sign in...")

        self.token_manager.start_browser_login(callback=self._login_result.emit)

    def _on_login_result(self, success: bool, email: str, msg: str) -> None:
        if success:
            self._refresh_status()
            self.account_changed.emit(email or "connected")
        else:
            self.token_status_lbl.setText(f"Error: {msg}")

    def _on_refresh_token(self) -> None:
        ok = self.token_manager.refresh()
        if ok:
            QMessageBox.information(self, "Token Refreshed", "Google OAuth token refreshed successfully.")
            self._refresh_status()
            self.account_changed.emit(self.token_manager.user_email or "connected")
        else:
            QMessageBox.warning(self, "Refresh Failed", "Could not refresh token. Please sign in again.")

    def _on_disconnect(self) -> None:
        confirm = QMessageBox.question(
            self,
            "Disconnect Account",
            "Are you sure you want to disconnect your Google account from Antigravity Desktop Agent?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            self.token_manager.logout()
            self._refresh_status()
            self.account_changed.emit("")

