"""System tray icon with a live (rebuilt on open) context menu."""

import logging
from typing import Callable, Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from ..config import ASSETS_DIR, ASSISTANT_NAME

logger = logging.getLogger("antigravity.ui.tray")

MENU_QSS = """
QMenu { background-color: #161926; color: #F1F5F9; border: 1px solid rgba(0, 240, 255, 0.35); border-radius: 10px; padding: 6px; }
QMenu::item { padding: 6px 22px 6px 22px; border-radius: 6px; }
QMenu::item:selected { background-color: #00F0FF; color: #08090E; }
QMenu::separator { height: 1px; background: rgba(255, 255, 255, 0.08); margin: 5px 8px; }
QMenu::indicator { width: 12px; height: 12px; left: 6px; }
"""


def robot_icon() -> QIcon:
    png = ASSETS_DIR / "ada.png"
    if png.is_file():
        return QIcon(str(png))
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#F4F7FB"))
    p.drawRoundedRect(QRectF(4, 8, 56, 48), 22, 22)
    p.setBrush(QColor("#0D0F17"))
    p.drawRoundedRect(QRectF(11, 18, 42, 26), 12, 12)
    p.setBrush(QColor("#00F0FF"))
    p.drawRoundedRect(QRectF(19, 23, 8, 15), 4, 4)
    p.drawRoundedRect(QRectF(37, 23, 8, 15), 4, 4)
    p.end()
    return QIcon(pix)


class SystemTrayManager:
    def __init__(self, fill_menu: Callable[[QMenu], None], on_activate: Callable[[], None], parent: Optional[QWidget] = None):
        self.tray = QSystemTrayIcon(parent)
        self.tray.setIcon(robot_icon())
        self.tray.setToolTip(f"{ASSISTANT_NAME} - Ctrl+0 to talk, Ctrl+Q to hide")
        self.menu = QMenu()
        self.menu.setStyleSheet(MENU_QSS)
        self.menu.aboutToShow.connect(lambda: fill_menu(self.menu))
        fill_menu(self.menu)
        self.tray.setContextMenu(self.menu)
        self._on_activate = on_activate
        self.tray.activated.connect(self._activated)

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._on_activate()

    def show(self) -> None:
        self.tray.show()

    def hide(self) -> None:
        self.tray.hide()

    def show_notification(self, title: str, message: str) -> None:
        self.tray.showMessage(title, message, QSystemTrayIcon.Information, 3000)
