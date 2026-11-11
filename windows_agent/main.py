"""ADA Desktop Agent entry point."""

import io
import logging
import logging.handlers
import os
import sys

if sys.stdout is None:
    sys.stdout = io.StringIO()
if sys.stderr is None:
    sys.stderr = io.StringIO()

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
                      "--autoplay-policy=no-user-gesture-required --ignore-gpu-blocklist --enable-gpu-rasterization --enable-unsafe-swiftshader")

from PySide6 import QtWebEngineWidgets  # noqa: F401  (must be imported before QApplication)
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from src.config import APP_ID, APP_NAME, ASSETS_DIR, LOGS_DIR

INSTANCE_KEY = f"ADA-DesktopAgent-{os.environ.get('USERNAME', 'user')}"


def setup_logging() -> None:
    handler = logging.handlers.RotatingFileHandler(str(LOGS_DIR / "agent.log"), maxBytes=2_000_000, backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] (%(name)s) %(message)s",
                        datefmt="%H:%M:%S", handlers=[handler, logging.StreamHandler(sys.stdout)])
    log = logging.getLogger("antigravity.crash")
    sys.excepthook = lambda t, v, tb: log.critical("Unhandled exception", exc_info=(t, v, tb))


def already_running() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main() -> int:
    setup_logging()
    logging.getLogger("antigravity.main").info(f"Starting {APP_NAME}")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    icon = ASSETS_DIR / "ada.png"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    if already_running():
        return 0

    from src.ui.app import DesktopApplication
    desktop_app = DesktopApplication(app)
    server = QLocalServer()
    QLocalServer.removeServer(INSTANCE_KEY)
    server.listen(INSTANCE_KEY)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), desktop_app.bring_to_front()))
    desktop_app.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
