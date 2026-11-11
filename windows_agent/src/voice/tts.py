"""Offline neural text-to-speech (Kokoro, bundled in the app) with sentence streaming.
Audio chunks are handed to a sink (the 3D robot window plays them with lip/face sync);
if no sink is attached, chunks are played locally. Windows SAPI is the last-resort fallback."""

import base64
import logging
import os
import queue
import re
import threading
import time
from typing import Callable, Optional

import numpy as np

from ..config import KOKORO_MODEL, KOKORO_VOICES, DEFAULT_VOICE_EN, DEFAULT_VOICE_HI

logger = logging.getLogger("antigravity.tts")
SAMPLE_RATE = 24000

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+")
SENTENCE_RE = re.compile(r"(.+?[.!?।]+[\"')\]]*)(\s+|$)", re.S)


def clean_for_speech(text: str) -> str:
    t = re.sub(r"```.*?```", " I've put the details in my panel. ", text or "", flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", "the link", t)
    t = re.sub(r"[*_#>|~]+", " ", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    t = EMOJI_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def split_sentences(buffer: str, final: bool = False):
    """Returns (ready_sentences, remainder). Long clauses are cut at commas for faster first audio."""
    out = []
    pos = 0
    for m in SENTENCE_RE.finditer(buffer):
        if m.end() == len(buffer) and not final and not m.group(2):
            break
        out.append(m.group(1).strip())
        pos = m.end()
    rest = buffer[pos:]
    if not out and len(rest) > 140:
        cut = max(rest.rfind(", ", 0, 140), rest.rfind("; ", 0, 140))
        if cut > 40:
            out.append(rest[:cut + 1].strip())
            rest = rest[cut + 2:]
    if final and rest.strip():
        out.append(rest.strip())
        rest = ""
    return [s for s in out if s], rest


def is_devanagari_script(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text))


class NeuralVoice:
    """Lazy Kokoro loader + synthesizer."""

    def __init__(self):
        self._kokoro = None
        self._lock = threading.Lock()
        self._failed = False
        self.ready = threading.Event()

    def load(self) -> bool:
        with self._lock:
            if self._kokoro is not None or self._failed:
                return self._kokoro is not None
            try:
                import onnxruntime as ort
                from kokoro_onnx import Kokoro
                so = ort.SessionOptions()
                so.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
                so.inter_op_num_threads = 1
                so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                sess = ort.InferenceSession(str(KOKORO_MODEL), so, providers=["CPUExecutionProvider"])
                self._kokoro = Kokoro.from_session(sess, str(KOKORO_VOICES))
                t = time.perf_counter()
                self._kokoro.create("Ready.", voice=DEFAULT_VOICE_EN, lang="en-us")
                logger.info(f"Kokoro neural voice ready (warmup {(time.perf_counter() - t) * 1000:.0f} ms)")
            except Exception as e:
                logger.error(f"Kokoro TTS unavailable, falling back to Windows voice: {e}")
                self._failed = True
                self._kokoro = None
            finally:
                self.ready.set()
            return self._kokoro is not None

    @property
    def available(self) -> bool:
        return self._kokoro is not None

    def synth(self, text: str, voice: str, speed: float) -> Optional[np.ndarray]:
        if not self.load():
            return None
        lang = "hi" if is_devanagari_script(text) else "en-us"
        if lang == "hi" and not voice.startswith("h"):
            voice = DEFAULT_VOICE_HI
        try:
            samples, _ = self._kokoro.create(text, voice=voice, speed=speed, lang=lang)
            return np.clip(samples * 32767, -32768, 32767).astype(np.int16)
        except Exception as e:
            logger.warning(f"Kokoro synthesis failed: {e}")
            return None


def sapi_synth(text: str) -> Optional[np.ndarray]:
    """Windows SAPI fallback (prefers a male English voice), rendered to 24 kHz PCM."""
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        for v in voice.GetVoices():
            desc = v.GetDescription().lower()
            if any(n in desc for n in ("david", "ravi", "mark", "george", "guy")):
                voice.Voice = v
                break
        stream = win32com.client.Dispatch("SAPI.SpMemoryStream")
        fmt = win32com.client.Dispatch("SAPI.SpAudioFormat")
        fmt.Type = 26
        stream.Format = fmt
        voice.AudioOutputStream = stream
        voice.Rate = 1
        voice.Speak(text)
        data = bytes(stream.GetData())
        return np.frombuffer(data, dtype=np.int16).copy()
    except Exception as e:
        logger.error(f"SAPI synthesis failed: {e}")
        return None


class TextToSpeechEngine:
    """Sentence-streaming speaker. say() is non-blocking; sessions end with finish()."""

    def __init__(self, voice_hi: str = DEFAULT_VOICE_HI, voice_en: str = DEFAULT_VOICE_EN):
        self.voice_hi = voice_hi
        self.voice_en = voice_en
        self.speed = 1.05
        self.neural = NeuralVoice()
        self.sink: Optional[Callable[[str, int, bytes, str], None]] = None
        self.sink_stop: Optional[Callable[[], None]] = None
        self.on_done: Optional[Callable[[str], None]] = None
        self.on_start: Optional[Callable[[str], None]] = None
        self._q: "queue.Queue" = queue.Queue()
        self._session = None
        self._generation = 0
        self._sent = 0
        self._done = 0
        self._finished = False
        self._lock = threading.Lock()
        self._local_q: Optional["queue.Queue"] = None
        threading.Thread(target=self._worker, daemon=True, name="TTSWorker").start()

    def preload_async(self) -> None:
        threading.Thread(target=self.neural.load, daemon=True, name="TTSPreload").start()

    @staticmethod
    def is_devanagari_script(text: str) -> bool:
        return is_devanagari_script(text)

    def detect_voice(self, text: str, force_english: bool = True) -> str:
        if not force_english and is_devanagari_script(text):
            return self.voice_hi
        return self.voice_en

    # -------- session API --------
    def begin(self, session_id: str) -> None:
        with self._lock:
            self._generation += 1
            self._session = session_id
            self._sent = self._done = 0
            self._finished = False

    def say(self, text: str) -> None:
        clean = clean_for_speech(text)
        if clean and self._session is not None:
            self._q.put((self._generation, self._session, clean))

    def finish(self) -> None:
        if self._session is None:
            return
        self._q.put((self._generation, self._session, None))

    def speak(self, text: str, voice: Optional[str] = None, blocking: bool = False) -> None:
        """One-shot speech (keeps the legacy API)."""
        sid = f"say-{time.time():.3f}"
        self.begin(sid)
        sentences, _ = split_sentences(clean_for_speech(text), final=True)
        for s in sentences:
            self.say(s)
        self.finish()
        if blocking:
            while self.is_speaking():
                time.sleep(0.05)

    def chunk_finished(self, session_id: str) -> None:
        with self._lock:
            if session_id != self._session:
                return
            self._done += 1
        self._check_done()

    def _check_done(self) -> None:
        fire = None
        with self._lock:
            if self._session and self._finished and self._done >= self._sent:
                fire = self._session
                self._session = None
        if fire and self.on_done:
            self.on_done(fire)

    def stop(self) -> None:
        with self._lock:
            self._generation += 1
            self._session = None
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass
        if self.sink_stop:
            try:
                self.sink_stop()
            except Exception:
                pass
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass

    def is_speaking(self) -> bool:
        with self._lock:
            return self._session is not None

    # -------- worker --------
    def _worker(self) -> None:
        while True:
            gen, sid, text = self._q.get()
            if gen != self._generation:
                continue
            if text is None:
                with self._lock:
                    if gen == self._generation:
                        self._finished = True
                self._check_done()
                continue
            t0 = time.perf_counter()
            pcm = self.neural.synth(text, self.voice_en, self.speed)
            if pcm is None:
                pcm = sapi_synth(text)
            if pcm is None or gen != self._generation:
                continue
            logger.info(f"TTS {len(pcm) / SAMPLE_RATE:.1f}s audio in {(time.perf_counter() - t0) * 1000:.0f} ms")
            with self._lock:
                seq = self._sent
                self._sent += 1
            if seq == 0 and self.on_start:
                self.on_start(sid)
            if self.sink:
                self.sink(sid, seq, pcm.tobytes(), text)
            else:
                self._play_local(sid, pcm)

    def _play_local(self, sid: str, pcm: np.ndarray) -> None:
        if self._local_q is None:
            self._local_q = queue.Queue()
            threading.Thread(target=self._local_player, daemon=True, name="TTSLocalPlay").start()
        self._local_q.put((sid, pcm))

    def _local_player(self) -> None:
        while True:
            sid, pcm = self._local_q.get()
            try:
                import sounddevice as sd
                if sid == self._session:
                    sd.play(pcm, SAMPLE_RATE, blocking=True)
            except Exception as e:
                logger.error(f"Local playback failed: {e}")
            self.chunk_finished(sid)


def pcm_to_b64(pcm_bytes: bytes) -> str:
    return base64.b64encode(pcm_bytes).decode("ascii")
