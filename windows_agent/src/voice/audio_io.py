"""Microphone capture with automatic end-of-speech detection (energy VAD with adaptive noise floor)."""

import io
import logging
import threading
import time
import wave
from typing import Callable, Optional

import numpy as np

logger = logging.getLogger("antigravity.audio_io")

SAMPLE_RATE = 16000
CHANNELS = 1
BLOCK = 480  # 30 ms


def pcm_to_wav(pcm: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.astype(np.int16).tobytes())
    return buf.getvalue()


class SpeechDetector:
    """Pure-python VAD state machine (separate from the audio device so it can be unit tested)."""

    def __init__(self, end_silence_ms: int = 850, sensitivity: float = 1.0, block_ms: int = 30):
        self.end_silence_ms = end_silence_ms
        self.sensitivity = max(0.3, min(3.0, sensitivity))
        self.block_ms = block_ms
        self.noise = None
        self.blocks = 0
        self.loud_run = 0
        self.silence_ms = 0
        self.speech_started = False
        self.speech_start_block = 0
        self.last_voice_block = 0

    def threshold(self) -> float:
        base = self.noise if self.noise is not None else 150.0
        return max(base * 2.6, 260.0) / self.sensitivity

    def feed(self, rms: float) -> str:
        """Returns 'silence', 'speech', 'started' or 'ended'."""
        self.blocks += 1
        if self.noise is None:
            self.noise = rms
        elif not self.speech_started or rms < self.threshold() * 0.6:
            a = 0.08 if rms < self.noise else 0.01
            self.noise = (1 - a) * self.noise + a * rms
        thr = self.threshold()
        if not self.speech_started:
            self.loud_run = self.loud_run + 1 if rms > thr else 0
            if self.loud_run >= 3 and self.blocks > 3:
                self.speech_started = True
                self.speech_start_block = self.blocks - self.loud_run
                self.last_voice_block = self.blocks
                return "started"
            return "silence"
        if rms > thr * 0.7:
            self.silence_ms = 0
            self.last_voice_block = self.blocks
            return "speech"
        self.silence_ms += self.block_ms
        if self.silence_ms >= self.end_silence_ms:
            return "ended"
        return "speech"


class AudioRecorder:
    """Records from the default microphone; auto-stops after the user finishes speaking."""

    def __init__(self, sample_rate: int = SAMPLE_RATE):
        self.sample_rate = sample_rate
        self._frames: list = []
        self._is_recording = False
        self._stream = None
        self._lock = threading.Lock()
        self._detector: Optional[SpeechDetector] = None
        self._started_at = 0.0
        self.on_level: Optional[Callable[[float], None]] = None
        self.on_auto_stop: Optional[Callable[[str], None]] = None
        self.max_seconds = 30.0
        self.no_speech_timeout = 7.0
        self._fired = False

    def start_recording(self, end_silence_ms: int = 850, sensitivity: float = 1.0) -> bool:
        import sounddevice as sd
        with self._lock:
            if self._is_recording:
                return True
            self._frames = []
            self._detector = SpeechDetector(end_silence_ms, sensitivity)
            self._started_at = time.monotonic()
            self._fired = False
            self._is_recording = True
            try:
                self._stream = sd.InputStream(samplerate=self.sample_rate, channels=CHANNELS, dtype="int16",
                                              blocksize=BLOCK, callback=self._callback, latency="low")
                self._stream.start()
                logger.info("Microphone open")
                return True
            except Exception as e:
                logger.error(f"Failed to open microphone: {e}")
                self._is_recording = False
                self._stream = None
                return False

    def _callback(self, indata, frames, time_info, status):
        if not self._is_recording:
            return
        block = indata[:, 0].copy()
        self._frames.append(block)
        rms = float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))
        det = self._detector
        result = det.feed(rms) if det else "silence"
        if self.on_level and det and det.blocks % 2 == 0:
            self.on_level(min(1.0, (rms / 2600.0) ** 0.6))
        elapsed = time.monotonic() - self._started_at
        reason = None
        if result == "ended":
            reason = "speech_end"
        elif det and not det.speech_started and elapsed > self.no_speech_timeout:
            reason = "no_speech"
        elif elapsed > self.max_seconds:
            reason = "max_length"
        if reason and not self._fired and self.on_auto_stop:
            self._fired = True
            threading.Thread(target=self.on_auto_stop, args=(reason,), daemon=True).start()

    def heard_speech(self) -> bool:
        return bool(self._detector and self._detector.speech_started)

    def stop_recording(self) -> bytes:
        """Stops recording and returns trimmed WAV bytes (empty if nothing useful)."""
        with self._lock:
            if not self._is_recording:
                return b""
            self._is_recording = False
            if self._stream is not None:
                try:
                    self._stream.stop()
                    self._stream.close()
                except Exception:
                    pass
                self._stream = None
            frames, det = self._frames, self._detector
            self._frames = []
        if not frames:
            return b""
        audio = np.concatenate(frames)
        if det and det.speech_started:
            pre = max(0, (det.speech_start_block - 10) * BLOCK)
            post = min(len(audio), (det.last_voice_block + 12) * BLOCK)
            audio = audio[pre:post]
        logger.info(f"Captured {len(audio) / self.sample_rate:.1f}s of audio")
        if len(audio) < self.sample_rate * 0.25:
            return b""
        return pcm_to_wav(audio, self.sample_rate)

    def cancel(self) -> None:
        self.stop_recording()

    def is_recording(self) -> bool:
        return self._is_recording
