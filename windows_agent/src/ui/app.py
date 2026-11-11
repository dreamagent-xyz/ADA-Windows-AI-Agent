"""Application coordinator: Ctrl+0 -> listen -> transcribe -> act -> speak, with the 3D robot reacting live.
Everything runs autonomously; the only dialog is the optional Google sign-in the user opens themselves."""

import logging
import os
import sys
import threading
import time
import uuid

from PySide6.QtCore import QObject, QPoint, Signal, Slot, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication
from PySide6.QtWidgets import QApplication, QMenu

from ..config import APP_NAME, ASSISTANT_NAME, AVATAR_THEMES, VOICES, config
from ..core.agent import DesktopAgent
from ..voice.audio_io import AudioRecorder
from ..voice.hotkey import GlobalHotkeyManager
from ..voice.stt import SpeechToTextEngine
from ..voice.tts import TextToSpeechEngine
from .avatar_window import RobotWindow
from .overlay import AssistantOverlay
from .tray import MENU_QSS, SystemTrayManager

logger = logging.getLogger("antigravity.ui.app")

HOLD_SECONDS = 0.6
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "ADA Desktop Agent"


class _Bus(QObject):
    """Cross-thread signals (hotkey hook, audio callback, STT/agent/TTS workers -> Qt main thread)."""
    ptt_down = Signal()
    ptt_up = Signal(float)
    esc = Signal()
    hide = Signal()
    auto_stop = Signal(str)
    mic_level = Signal(float)
    transcript = Signal(str, str)
    agent_status = Signal(str)
    agent_log = Signal(str, str)
    agent_done = Signal(str, str)
    tts_chunk = Signal(str, int, object, str)
    tts_start = Signal(str)
    tts_done = Signal(str)
    auth_required = Signal()


class DesktopApplication(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.bus = _Bus()
        self.state = "idle"
        self._agent_status = "idle"
        self._chunks = 0
        self._task_id = ""
        self.hidden = False
        self._robot_ok = True

        self.tts = TextToSpeechEngine(voice_en=config.voice_en)
        self.tts.speed = config.voice_speed
        self.tts.on_start = self.bus.tts_start.emit
        self.tts.on_done = self.bus.tts_done.emit
        self.tts.preload_async()
        self.recorder = AudioRecorder()
        self.recorder.on_level = self.bus.mic_level.emit
        self.recorder.on_auto_stop = self.bus.auto_stop.emit
        self.stt = SpeechToTextEngine(use_google=config.stt_google, use_windows=config.stt_windows)
        self.stt.warmup()

        self.agent = DesktopAgent()
        self.agent.on_status_change = self.bus.agent_status.emit
        self.agent.on_log_update = self.bus.agent_log.emit
        self.agent.on_say = self._agent_say
        self.agent.on_auth_required = self.bus.auth_required.emit

        self.robot = RobotWindow()
        self.panel = AssistantOverlay()
        self.tray = SystemTrayManager(fill_menu=self._fill_menu, on_activate=self.bring_to_front)
        self.hotkeys = GlobalHotkeyManager(on_ptt_start=self.bus.ptt_down.emit, on_ptt_stop=self.bus.ptt_up.emit,
                                           on_emergency_stop=self.bus.esc.emit, on_hide=self.bus.hide.emit)
        self._wire()

    def _wire(self) -> None:
        b = self.bus
        b.ptt_down.connect(self._on_ptt_down)
        b.ptt_up.connect(self._on_ptt_up)
        b.esc.connect(self._on_esc)
        b.hide.connect(self.hide_assistant)
        b.auto_stop.connect(self._finish_listening)
        b.mic_level.connect(self.robot.level)
        b.transcript.connect(self._on_transcript)
        b.agent_status.connect(self._on_agent_status)
        b.agent_log.connect(self.panel.append_log)
        b.agent_done.connect(self._on_agent_done)
        b.tts_chunk.connect(self._on_tts_chunk)
        b.tts_start.connect(self._on_tts_start)
        b.tts_done.connect(self._on_tts_done)
        b.auth_required.connect(self._open_auth_dialog)
        self.robot.ready.connect(self._on_robot_ready)
        self.robot.chunk_ended.connect(self._on_chunk_ended)
        self.robot.clicked.connect(self._toggle_listening)
        self.robot.double_clicked.connect(self.toggle_panel)
        self.robot.menu_requested.connect(self._show_robot_menu)
        self.panel.instruction_submitted.connect(self.run_instruction)
        self.panel.emergency_stop_clicked.connect(self.emergency_stop)
        self.panel.model_changed.connect(self._on_model_changed)
        self.panel.auth_button_clicked.connect(self._open_auth_dialog)
        self.panel.ptt_pressed.connect(self._toggle_listening)
        self.panel.voice_toggle_clicked.connect(self._on_panel_voice_toggle)

    # ---------------- lifecycle ---------------- #

    def start(self) -> None:
        self.tray.show()
        self.robot.show()
        self.hotkeys.start()
        self.panel.update_auth_status(self.agent.token_manager.user_email)
        self.panel.refresh_history(self.agent.memory.list_recent_tasks())
        self.panel.append_chat("assistant", f"Hi! I'm {ASSISTANT_NAME}. Press Ctrl+0 (or click me) and tell me what to do. "
                                            "Hold Ctrl+0 to talk as long as you like, press Esc to stop me, "
                                            "and Ctrl+Q to hide me until you need me again.")
        if not self.agent.has_credentials():
            self.panel.append_chat("assistant", "Connect your Google account with the button at the top so I can think. "
                                                "Simple commands like \"open Notepad\" already work.")
            self.show_panel()
        self._apply_autostart()
        threading.Thread(target=self.agent.client.warmup, daemon=True, name="APIWarmup").start()

    def exit_app(self) -> None:
        self.hotkeys.stop()
        self.agent.stop()
        self.tts.stop()
        self.recorder.cancel()
        self.stt.shutdown()
        self.tray.hide()
        self.robot.close()
        self.panel.close()
        self.app.quit()

    def bring_to_front(self) -> None:
        self.show_assistant()
        self.show_panel()

    @Slot()
    def show_assistant(self) -> None:
        self.hidden = False
        self.hotkeys.hide_armed = True
        if self._robot_ok:
            self.robot.setVisible(True)
            self.robot.raise_()
        else:
            self.show_panel()

    @Slot()
    def hide_assistant(self) -> None:
        """Ctrl+Q: stop listening, speaking and any running task, then get out of the way completely."""
        logger.info("Hiding ADA")
        self.hidden = True
        self.hotkeys.hide_armed = False
        self.recorder.cancel()
        self._interrupt()
        self._task_id = ""
        self._agent_status = "idle"
        self._set_state("idle")
        self.robot.level(0.0)
        self.robot.caption("", "")
        self.robot.stop_walk()
        self.robot.setVisible(False)
        self.panel.hide()

    @Slot(bool)
    def _on_robot_ready(self, ok: bool) -> None:
        if not ok:
            self._robot_ok = False
            self.tts.sink = None
            self.robot.hide()
            if not self.hidden:
                self.show_panel()
            self.panel.append_log("warning", "3D robot view unavailable on this PC (WebGL). Voice and tasks still work.")
            return
        self.tts.sink = self.bus.tts_chunk.emit
        if self.hidden:
            return
        self.robot.gesture("wave")
        if not config.first_run_done:
            config.first_run_done = True
            config.save()
            self._notify(f"Hi! I'm {ASSISTANT_NAME}, your desktop buddy. Press Control and Zero, then tell me what to do.")
        else:
            self.robot.caption(ASSISTANT_NAME, "Ready! Ctrl+0 to talk, Ctrl+Q to hide me.", 3500)

    # ---------------- state ---------------- #

    def _set_state(self, state: str, label: str = "") -> None:
        self.state = state
        self.robot.set_state(state, label)
        self.panel.set_status(state)

    def _after_speech(self) -> None:
        if self.state == "listening" or self._chunks > 0:
            return
        if self.agent.is_busy() and self._agent_status in ("thinking", "executing"):
            self._set_state(self._agent_status)
        elif self.tts.is_speaking():
            return
        elif self.state != "idle":
            self._set_state("idle")

    def _notify(self, text: str, hold_ms: int = 4000) -> None:
        """Short spoken + captioned message (only used while no task is running)."""
        self.robot.caption(ASSISTANT_NAME, text, hold_ms)
        if config.voice_enabled:
            self.tts.speak(text)

    # ---------------- listening ---------------- #

    @Slot()
    def _on_ptt_down(self) -> None:
        if self.hidden:
            self.show_assistant()
        if self.state == "listening":
            self._finish_listening("manual")
        else:
            self._start_listening()

    @Slot(float)
    def _on_ptt_up(self, held: float) -> None:
        if self.state == "listening" and held >= HOLD_SECONDS:
            self._finish_listening("released")

    @Slot()
    def _toggle_listening(self) -> None:
        self._on_ptt_down()

    def _start_listening(self) -> None:
        self._interrupt()
        if not self.recorder.start_recording(config.end_of_speech_ms, config.mic_sensitivity):
            self._set_state("error", "No microphone")
            self.robot.caption(ASSISTANT_NAME, "I can't open your microphone. Please check that one is connected.", 5000)
            QTimer.singleShot(4000, self._after_speech)
            return
        self._set_state("listening")
        self.robot.caption(ASSISTANT_NAME, "I'm listening...")

    @Slot(str)
    def _finish_listening(self, reason: str) -> None:
        if self.state != "listening":
            return
        wav = self.recorder.stop_recording()
        self.robot.level(0.0)
        if not wav or reason == "no_speech":
            self._set_state("idle")
            self.robot.caption(ASSISTANT_NAME, "I didn't hear anything.", 2500)
            self.robot.mood("sad", 1800)
            return
        self._set_state("thinking", "Understanding")
        threading.Thread(target=self._transcribe, args=(wav,), daemon=True, name="STTWorker").start()

    def _transcribe(self, wav: bytes) -> None:
        try:
            t = self.stt.transcribe(wav)
            self.bus.transcript.emit(t.text, t.prompt_hint())
        except Exception as e:
            logger.error(f"STT failed: {e}", exc_info=True)
            self.bus.transcript.emit("", "")

    @Slot(str, str)
    def _on_transcript(self, text: str, hint: str) -> None:
        if self.state != "thinking":
            return
        if not text:
            self._set_state("idle")
            self.robot.mood("sad", 1800)
            self._notify("Sorry, I didn't catch that.", 2500)
            return
        self.run_instruction(text, hint)

    # ---------------- tasks ---------------- #

    @Slot(str)
    def run_instruction(self, text: str, hint: str = "") -> None:
        text = (text or "").strip()
        if not text:
            return
        self._interrupt()
        self.panel.append_chat("user", text)
        self.robot.caption("You", text)
        self._agent_status = "thinking"
        self._set_state("thinking")
        self._task_id = f"task-{uuid.uuid4().hex[:8]}"
        self.tts.begin(self._task_id)
        threading.Thread(target=self._agent_worker, args=(self._task_id, text, hint), daemon=True, name="AgentTask").start()

    def _agent_worker(self, task_id: str, text: str, hint: str) -> None:
        deadline = time.monotonic() + 8
        while self.agent.is_busy() and time.monotonic() < deadline:
            time.sleep(0.05)
        reply = self.agent.execute_instruction(text, hint) if task_id == self._task_id else ""
        self.bus.agent_done.emit(task_id, reply)

    def _agent_say(self, text: str) -> None:
        if config.voice_enabled:
            self.tts.say(text)

    @Slot(str)
    def _on_agent_status(self, status: str) -> None:
        self._agent_status = status
        if self.state != "listening" and self._chunks == 0:
            self._set_state(status)

    @Slot(str, str)
    def _on_agent_done(self, task_id: str, reply: str) -> None:
        if task_id != self._task_id:
            return
        self._agent_status = "idle"
        if reply:
            self.panel.append_chat("assistant", reply)
            if not config.voice_enabled:
                self.robot.caption(ASSISTANT_NAME, reply, 6000)
        self.panel.refresh_history(self.agent.memory.list_recent_tasks())
        self.tts.finish()
        if not config.voice_enabled or not self.tts.is_speaking():
            self._after_speech()

    # ---------------- speech output ---------------- #

    @Slot(str, int, object, str)
    def _on_tts_chunk(self, session_id: str, seq: int, pcm: bytes, text: str) -> None:
        self._chunks += 1
        self.robot.speak(session_id, seq, pcm, text)
        if self.state != "listening":
            self._set_state("speaking")

    @Slot(str)
    def _on_chunk_ended(self, session_id: str) -> None:
        self.tts.chunk_finished(session_id)
        self._chunks = max(0, self._chunks - 1)
        if self._chunks == 0:
            self._after_speech()

    @Slot(str)
    def _on_tts_start(self, _session_id: str) -> None:
        if self.tts.sink is None and self.state != "listening":
            self._set_state("speaking")

    @Slot(str)
    def _on_tts_done(self, _session_id: str) -> None:
        self._chunks = 0
        self._after_speech()

    def _interrupt(self) -> None:
        if self.agent.is_busy():
            self.agent.stop()
        self.tts.stop()
        self.robot.stop_speaking()
        self._chunks = 0

    @Slot()
    def _on_esc(self) -> None:
        if self.state != "idle" or self.agent.is_busy():
            self.emergency_stop()

    @Slot()
    def emergency_stop(self) -> None:
        logger.warning("Stop requested")
        self.recorder.cancel()
        self._interrupt()
        self._agent_status = "idle"
        self._set_state("idle")
        self.robot.caption(ASSISTANT_NAME, "Okay, stopped.", 2000)
        self.panel.append_log("danger", "Stopped by user.")

    # ---------------- panel, menus, settings ---------------- #

    def show_panel(self) -> None:
        screen = (self.robot.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        r = self.robot.frameGeometry()
        x = r.left() - self.panel.width() - 8
        if x < screen.left():
            x = min(r.right() + 8, screen.right() - self.panel.width())
        y = max(screen.top(), min(r.bottom() - self.panel.height(), screen.bottom() - self.panel.height()))
        self.panel.move(x, y)
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    @Slot()
    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.show_panel()

    @Slot(QPoint)
    def _show_robot_menu(self, pos: QPoint) -> None:
        menu = QMenu()
        menu.setStyleSheet(MENU_QSS)
        self._fill_menu(menu)
        menu.exec(pos if not pos.isNull() else QCursor.pos())

    def _fill_menu(self, menu: QMenu) -> None:
        menu.clear()

        def add(parent, text, fn, checked=None):
            act = QAction(text, parent)
            if checked is not None:
                act.setCheckable(True)
                act.setChecked(checked)
            act.triggered.connect(fn)
            parent.addAction(act)
            return act

        add(menu, "Talk to me  (Ctrl+0)", self._toggle_listening)
        add(menu, "Open chat panel", self.show_panel)
        if self.hidden:
            add(menu, f"Show {ASSISTANT_NAME}  (Ctrl+0)", self.show_assistant)
        else:
            add(menu, f"Hide {ASSISTANT_NAME}  (Ctrl+Q)", self.hide_assistant)
        menu.addSeparator()
        looks = menu.addMenu("Look")
        look_group = QActionGroup(looks)
        for tid, label in AVATAR_THEMES.items():
            look_group.addAction(add(looks, label, lambda _=False, t=tid: self._set_theme(t), config.avatar_theme == tid))
        add(menu, "Voice replies", self._toggle_voice, config.voice_enabled)
        voices = menu.addMenu("Voice")
        group = QActionGroup(voices)
        for vid, label in VOICES.items():
            act = add(voices, label, lambda _=False, v=vid: self._set_voice(v), config.voice_en == vid)
            group.addAction(act)
        add(menu, "Walk around when idle", self._toggle_wander, config.avatar_wander)
        add(menu, "Start with Windows", self._toggle_autostart, config.start_with_windows)
        menu.addSeparator()
        add(menu, "Stop current task  (Esc)", self.emergency_stop)
        add(menu, f"Quit {ASSISTANT_NAME}", self.exit_app)

    def _toggle_voice(self) -> None:
        config.voice_enabled = not config.voice_enabled
        config.save()
        if not config.voice_enabled:
            self.tts.stop()
            self.robot.stop_speaking()

    @Slot(bool)
    def _on_panel_voice_toggle(self, enabled: bool) -> None:
        config.voice_enabled = not enabled
        self._toggle_voice()

    def _set_voice(self, voice: str) -> None:
        config.voice_en = voice
        config.save()
        self.tts.voice_en = voice
        self._notify("Hi! This is my new voice.", 2500)

    def _set_theme(self, theme: str) -> None:
        config.avatar_theme = theme
        config.save()
        self.robot.set_theme(theme)
        self.robot.gesture("celebrate")

    def _toggle_wander(self) -> None:
        config.avatar_wander = not config.avatar_wander
        config.save()
        if not config.avatar_wander:
            self.robot.stop_walk()

    def _toggle_autostart(self) -> None:
        config.start_with_windows = not config.start_with_windows
        config.save()
        self._apply_autostart()

    def _apply_autostart(self) -> None:
        if sys.platform != "win32":
            return
        exe = os.environ.get("ADA_LAUNCHER") or (sys.executable if getattr(sys, "frozen", False) else "")
        if not exe:
            return
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if config.start_with_windows:
                    winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, f'"{exe}"')
                else:
                    try:
                        winreg.DeleteValue(k, RUN_VALUE)
                    except FileNotFoundError:
                        pass
        except OSError as e:
            logger.info(f"Autostart update skipped: {e}")

    @Slot(str)
    def _on_model_changed(self, model: str) -> None:
        self.agent.model = model
        config.save()
        self.panel.append_log("info", f"Model switched to {model}")

    @Slot()
    def _open_auth_dialog(self) -> None:
        from .auth_dialog import GoogleAuthDialog
        self.show_panel()
        dlg = GoogleAuthDialog(self.agent.token_manager, self.panel)
        dlg.account_changed.connect(self.panel.update_auth_status)
        dlg.exec()
