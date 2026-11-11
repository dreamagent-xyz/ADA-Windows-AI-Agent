"""Voice pipeline pieces: sentence streaming, speech cleanup, VAD, TTS sessions, STT fusion, hotkeys, intents, config."""

import json
import time

import numpy as np
import pytest

from src.core import quick_intents
from src.voice import hotkey as hk
from src.voice.audio_io import SpeechDetector
from src.voice.stt import SpeechToTextEngine, Transcript
from src.voice.tts import TextToSpeechEngine, clean_for_speech, split_sentences


def test_split_sentences_streaming_and_final():
    ready, rest = split_sentences("Hi there. How are")
    assert ready == ["Hi there."] and rest == "How are"
    ready, rest = split_sentences("How are you", final=True)
    assert ready == ["How are you"] and rest == ""


def test_clean_for_speech_strips_markdown_urls_emoji():
    out = clean_for_speech("**Done!** Open https://x.com now 🎉\n- item")
    assert out == "Done! Open the link now item"


def test_speech_detector_start_and_end():
    det = SpeechDetector(end_silence_ms=300, block_ms=30)
    states = [det.feed(100.0) for _ in range(10)]
    assert set(states) == {"silence"}
    states = [det.feed(3000.0) for _ in range(10)]
    assert "started" in states
    states = [det.feed(100.0) for _ in range(12)]
    assert states[-1] == "ended"


def test_tts_session_reports_done_after_all_chunks(monkeypatch):
    tts = TextToSpeechEngine()
    monkeypatch.setattr(tts.neural, "synth", lambda text, voice, speed: np.zeros(2400, dtype=np.int16))
    chunks, done = [], []
    tts.sink = lambda sid, seq, pcm, text: chunks.append((sid, seq, text))
    tts.on_done = done.append
    tts.begin("s1")
    tts.say("One.")
    tts.say("Two.")
    tts.finish()
    for _ in range(100):
        if len(chunks) == 2:
            break
        time.sleep(0.02)
    assert [c[2] for c in chunks] == ["One.", "Two."] and done == []
    tts.chunk_finished("s1")
    tts.chunk_finished("s1")
    assert done == ["s1"] and tts.is_speaking() is False


def test_tts_finish_without_speech_fires_done():
    tts = TextToSpeechEngine()
    done = []
    tts.on_done = done.append
    tts.begin("empty")
    tts.finish()
    for _ in range(50):
        if done:
            break
        time.sleep(0.02)
    assert done == ["empty"]


def test_stt_prefers_confident_google_result(monkeypatch):
    stt = SpeechToTextEngine(use_google=True, use_windows=True)
    results = {"en-IN": Transcript("send hello to ghar", 0.92, "google-en-IN"), "en-US": Transcript("send hello to car", 0.7, "google-en-US")}
    monkeypatch.setattr(stt, "_google", lambda wav, lang: results[lang])
    monkeypatch.setattr(stt.windows, "recognize", lambda wav: Transcript("send yellow to ghar", 0.5, "windows"))
    out = stt.transcribe(b"x" * 5000)
    assert out.text == "send hello to ghar"
    assert "send hello to car" in out.prompt_hint()


def test_stt_falls_back_to_windows(monkeypatch):
    stt = SpeechToTextEngine()
    monkeypatch.setattr(stt, "_google", lambda wav, lang: Transcript(source="google"))
    monkeypatch.setattr(stt.windows, "recognize", lambda wav: Transcript("open notepad", 0.6, "windows"))
    assert stt.transcribe(b"x" * 5000).text == "open notepad"
    assert stt.transcribe(b"").text == ""


class _Data:
    def __init__(self, vk, flags=0):
        self.vkCode, self.flags = vk, flags


class _Listener:
    def __init__(self):
        self.suppressed = 0

    def suppress_event(self):
        self.suppressed += 1


def test_hotkey_ctrl_zero_press_release_and_esc(monkeypatch):
    events = []
    m = hk.GlobalHotkeyManager(on_ptt_start=lambda: events.append("start"), on_ptt_stop=lambda held: events.append(("stop", held >= 0)),
                               on_emergency_stop=lambda: events.append("esc"))
    m._listener = _Listener()
    monkeypatch.setattr(hk, "_ctrl_down", lambda: True)
    m._filter(hk.WM_KEYDOWN, _Data(hk.VK_ZERO))
    m._filter(hk.WM_KEYDOWN, _Data(hk.VK_ZERO))
    m._filter(hk.WM_KEYUP, _Data(hk.VK_ZERO))
    m._filter(hk.WM_KEYDOWN, _Data(hk.VK_ZERO, hk.LLKHF_INJECTED))
    m._filter(hk.WM_KEYDOWN, _Data(hk.VK_ESCAPE))
    assert events == ["start", ("stop", True), "esc"]
    assert m._listener.suppressed >= 2


def test_hotkey_zero_without_ctrl_is_ignored(monkeypatch):
    events = []
    m = hk.GlobalHotkeyManager(on_ptt_start=lambda: events.append("start"))
    m._listener = _Listener()
    monkeypatch.setattr(hk, "_ctrl_down", lambda: False)
    m._filter(hk.WM_KEYDOWN, _Data(hk.VK_ZERO))
    assert events == [] and m._listener.suppressed == 0


@pytest.mark.parametrize("text,expected", [
    ("open notepad", {"tool": "launch_application", "args": {"app_name": "notepad"}}),
    ("Please open WhatsApp.", {"tool": "launch_application", "args": {"app_name": "WhatsApp"}}),
    ("open youtube.com", {"tool": "open_url", "args": {"url": "youtube.com"}}),
    ("play lofi beats on youtube", {"tool": "play_youtube", "args": {"query": "lofi beats"}}),
    ("volume up", {"tool": "media_control", "args": {"action": "volume_up"}}),
    ("open whatsapp and send hello to ghar", None),
    ("start a timer for 5 minutes", None),
    ("open my secret thing", None),
])
def test_quick_intents(text, expected):
    class L:
        def resolve(self, name):
            return name if name.lower() in ("notepad", "whatsapp") else None
    assert quick_intents.match(text, L()) == expected


def test_config_migrates_old_female_voice(monkeypatch, tmp_path):
    from src import config as cfg_mod
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"voice_en": "af_heart", "model": "gemini-3.8-flash-medium", "avatar_x": 10}), encoding="utf-8")
    monkeypatch.setattr(cfg_mod, "SETTINGS_PATH", path)
    cfg = cfg_mod.AgentConfig.load()
    assert cfg.voice_en == "am_puck" and cfg.model == cfg_mod.DEFAULT_MODEL and cfg.avatar_x == -1  # robot re-docked (v3)
    cfg.voice_en = "af_heart"
    cfg.save()
    assert cfg_mod.AgentConfig.load().voice_en == "af_heart"
