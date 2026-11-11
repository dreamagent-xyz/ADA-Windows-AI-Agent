"""End-to-end smoke test of the full desktop app on a virtual display: real Qt robot window, real Kokoro voice,
real agent loop with a scripted AI reply and a fake WhatsApp skill.
Run: QTWEBENGINE_DISABLE_SANDBOX=1 xvfb-run -a python tests/smoke_app_flow.py"""

import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="ada_smoke_"))
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --autoplay-policy=no-user-gesture-required --ignore-gpu-blocklist")
from tests import winstubs  # noqa: E402

winstubs.install()

from PySide6 import QtWebEngineWidgets  # noqa: E402,F401
from PySide6.QtCore import QCoreApplication, QTimer, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.config import config  # noqa: E402
from tests.test_agent_loop import FakeClient, FakeTools, call_chunk, text_chunk  # noqa: E402

config.first_run_done = True
config.avatar_wander = False
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
qapp = QApplication(sys.argv)

from src.ui.app import DesktopApplication  # noqa: E402

app = DesktopApplication(qapp)
app.hotkeys.start = lambda: None
app.agent.client = FakeClient([[text_chunk("On it! "),
                                call_chunk("whatsapp_send_message", {"contact": "Ghar", "message": "Hello", "is_final_step": True})]])
app.agent.token_manager = app.agent.client.token_manager
app.agent.client.warmup = lambda: None
tools = FakeTools({"whatsapp_send_message": {"success": True, "summary": "Sent Hello to Ghar on WhatsApp."}})
app.agent.tools = tools
states = []
orig_set_state = app.robot.set_state
app.robot.set_state = lambda s, label="": (states.append(s), orig_set_state(s, label))
t0 = time.time()
phase = {"sent": False, "done": False, "voice": False}


class FakeRecorder:
    recording = False

    def start_recording(self, *a):
        self.recording = True
        return True

    def stop_recording(self):
        self.recording = False
        return b"RIFF" + b"\0" * 8000

    def cancel(self):
        self.recording = False


def voice_phase():
    from src.voice.stt import Transcript
    app.recorder = FakeRecorder()
    app.stt.transcribe = lambda wav: Transcript("open notepad", 0.93, "google-en-IN")
    tools.launcher.apps.add("notepad")
    tools.results["launch_application"] = {"success": True, "summary": "Opened notepad."}
    states.clear()
    app.bus.ptt_down.emit()
    QTimer.singleShot(400, lambda: app.bus.auto_stop.emit("speech_end"))
    QTimer.singleShot(200, voice_wait)


def voice_wait():
    if time.time() - t0 > 100:
        finish(False)
    elif states and states[-1] == "idle" and "speaking" in states and not app.tts.is_speaking():
        print("voice states:", states, flush=True)
        phase["voice"] = states[0] == "listening" and ("launch_application", {"app_name": "notepad"}) in tools.executed
        hide_phase()
    else:
        QTimer.singleShot(200, voice_wait)


def hide_phase():
    app.bus.ptt_down.emit()
    QTimer.singleShot(300, hide_now)


def hide_now():
    listening = app.state == "listening"
    app.bus.hide.emit()  # Ctrl+Q while listening
    QTimer.singleShot(300, lambda: check_hidden(listening))


def check_hidden(was_listening):
    phase["hidden"] = (was_listening and app.hidden and not app.robot.isVisible() and not app.panel.isVisible()
                       and app.state == "idle" and not app.recorder.recording and app.hotkeys.hide_armed is False)
    print("after Ctrl+Q:", {"hidden": app.hidden, "robot_visible": app.robot.isVisible(), "state": app.state,
                            "recording": app.recorder.recording, "armed": app.hotkeys.hide_armed}, flush=True)
    app.bus.ptt_down.emit()  # Ctrl+0 while hidden
    QTimer.singleShot(300, check_shown)


def check_shown():
    phase["shown"] = (app.robot.isVisible() and not app.hidden and app.state == "listening" and app.hotkeys.hide_armed
                      and (app.robot.width(), app.robot.height()) == (210, 230))
    print("after Ctrl+0:", {"robot_visible": app.robot.isVisible(), "state": app.state, "size": (app.robot.width(), app.robot.height())}, flush=True)
    app.emergency_stop()
    app._set_theme("spiderman")
    QTimer.singleShot(600, lambda: app.robot.view.page().runJavaScript(
        "document.getElementById('stage').dataset.theme + '|' + window.ADA.getTheme()", check_theme))


def check_theme(value):
    print("theme after switch:", value, "saved:", config.avatar_theme, flush=True)
    finish(phase["voice"] and phase["hidden"] and phase["shown"] and value == "spiderman|spiderman" and config.avatar_theme == "spiderman")


def step():
    elapsed = time.time() - t0
    if not phase["sent"] and app.robot.is_ready:
        phase["sent"] = True
        print(f"robot ready after {elapsed:.1f}s; sending instruction", flush=True)
        app.run_instruction("Open WhatsApp, search for Ghar and send Hello")
    if phase["sent"] and not phase["done"] and states and states[-1] == "idle" and "speaking" in states and not app.tts.is_speaking():
        phase["done"] = True
        app.robot.view.page().runJavaScript(
            "JSON.stringify({state: document.getElementById('stage').dataset.state, caption: document.getElementById('caption-text').textContent})",
            lambda v: (print("page:", v, flush=True), voice_phase()))
        return
    if elapsed > 100:
        finish(False)
        return
    QTimer.singleShot(200, step)


def finish(ok):
    print("states:", states, flush=True)
    print("tools executed:", tools.executed, flush=True)
    print("panel chat:", app.panel.chat_browser.toPlainText().replace("\n", " | ")[-300:], flush=True)
    print("RESULT", "PASS" if ok and tools.executed else "FAIL", flush=True)
    app.exit_app()


app.start()
QTimer.singleShot(200, step)
qapp.exec()
