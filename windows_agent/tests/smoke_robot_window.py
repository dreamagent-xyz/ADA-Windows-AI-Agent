"""Interactive smoke test of the real robot window (Qt WebEngine) + Kokoro voice + lip-sync bridge.
Run: QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 python tests/smoke_robot_window.py"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import winstubs  # noqa: E402

winstubs.install()
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --autoplay-policy=no-user-gesture-required")

from PySide6 import QtWebEngineWidgets  # noqa: E402,F401
from PySide6.QtCore import QCoreApplication, QObject, QTimer, Qt, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.ui.avatar_window import RobotWindow  # noqa: E402
from src.voice.tts import TextToSpeechEngine  # noqa: E402

QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
results = {"ready": None, "chunks_sent": 0, "chunks_ended": 0, "tts_done": False}
t0 = time.time()
robot = RobotWindow()
tts = TextToSpeechEngine()


class Bus(QObject):
    chunk = Signal(str, int, object, str)


bus = Bus()


def on_chunk(sid, seq, pcm, text):
    results["chunks_sent"] += 1
    robot.speak(sid, seq, pcm, text)


bus.chunk.connect(on_chunk)


def on_ready(ok):
    results["ready"] = ok
    print(f"robot ready={ok} after {time.time() - t0:.1f}s", flush=True)
    tts.sink = bus.chunk.emit
    tts.on_done = lambda sid: results.__setitem__("tts_done", True)
    robot.set_state("listening")
    robot.level(0.7)
    robot.set_state("thinking")
    tts.begin("smoke")
    tts.say("Hi! I'm ADA, your desktop buddy.")
    tts.say("I sent Hello to Ghar on WhatsApp.")
    tts.finish()


def on_chunk_end(sid):
    results["chunks_ended"] += 1
    tts.chunk_finished(sid)


robot.ready.connect(on_ready)
robot.chunk_ended.connect(on_chunk_end)
robot.show()


def check():
    if results["tts_done"] or time.time() - t0 > 90:
        robot.view.page().runJavaScript("JSON.stringify({state: document.getElementById('stage').dataset.state, pill: document.getElementById('pill-text').textContent, caption: document.getElementById('caption-text').textContent})",
                                        lambda v: (print("page:", v, flush=True), print("RESULT", results, flush=True), app.quit()))
        return
    QTimer.singleShot(250, check)


QTimer.singleShot(250, check)
app.exec()
sys.exit(0 if results["ready"] and results["tts_done"] and results["chunks_ended"] >= 2 else 1)
