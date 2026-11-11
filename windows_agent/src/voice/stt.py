"""Hybrid speech-to-text: Google AI recognition (en-IN + en-US in parallel) combined with the
offline Windows recognizer. The best transcript wins; the others are passed as alternatives."""

import io
import json
import logging
import os
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger("antigravity.stt")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

WINDOWS_SPEECH_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
try {
  Add-Type -AssemblyName System.Speech
  $all = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
  $pick = $null
  foreach ($c in @('en-IN','en-US','en-GB','en-AU')) { foreach ($r in $all) { if (-not $pick -and $r.Culture.Name -eq $c) { $pick = $r } } }
  if (-not $pick) { foreach ($r in $all) { if (-not $pick -and $r.Culture.Name.StartsWith('en')) { $pick = $r } } }
  if (-not $pick -and $all.Count -gt 0) { $pick = $all[0] }
  if (-not $pick) { [Console]::Out.WriteLine('NONE'); exit }
  $eng = New-Object System.Speech.Recognition.SpeechRecognitionEngine($pick)
  $eng.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
  [Console]::Out.WriteLine('READY ' + $pick.Culture.Name)
  while (($line = [Console]::In.ReadLine()) -ne $null) {
    try {
      $eng.SetInputToWaveFile($line)
      $texts = @(); $conf = 0.0
      while ($res = $eng.Recognize()) { $texts += $res.Text; if ($res.Confidence -gt $conf) { $conf = $res.Confidence } }
      $eng.SetInputToNull()
      [Console]::Out.WriteLine((@{ text = ($texts -join ' '); conf = $conf } | ConvertTo-Json -Compress))
    } catch { [Console]::Out.WriteLine((@{ text = ''; conf = 0; error = $_.Exception.Message } | ConvertTo-Json -Compress)) }
  }
} catch { [Console]::Out.WriteLine('NONE') }
"""


@dataclass
class Transcript:
    text: str = ""
    confidence: float = 0.0
    source: str = ""
    alternatives: List[str] = field(default_factory=list)

    def prompt_hint(self) -> str:
        alts = [a for a in self.alternatives if a and a.lower() != self.text.lower()]
        return f" (speech-recognition alternatives: {' | '.join(alts[:2])})" if alts else ""


class WindowsSpeechServer:
    """Keeps one hidden PowerShell process alive so offline recognition answers in ~300 ms."""

    def __init__(self):
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self.available: Optional[bool] = None
        self.culture = ""

    def start(self) -> None:
        with self._lock:
            if self._proc is not None or self.available is False:
                return
            try:
                from ..config import DATA_DIR
                script = DATA_DIR / "win_stt.ps1"
                script.write_text(WINDOWS_SPEECH_SCRIPT, encoding="utf-8-sig")
                self._proc = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW, bufsize=1)
                first = self._proc.stdout.readline().strip()
                self.available = first.startswith("READY")
                self.culture = first[6:] if self.available else ""
                logger.info(f"Windows speech recognizer: {first or 'unavailable'}")
                if not self.available:
                    self._kill()
            except Exception as e:
                logger.info(f"Windows speech recognizer unavailable: {e}")
                self.available = False
                self._kill()

    def _kill(self) -> None:
        if self._proc is not None:
            try:
                self._proc.kill()
            except Exception:
                pass
        self._proc = None

    def recognize(self, wav_bytes: bytes) -> Transcript:
        self.start()
        if not self.available:
            return Transcript(source="windows")
        fd, path = tempfile.mkstemp(suffix=".wav", prefix="ada_stt_")
        with os.fdopen(fd, "wb") as f:
            f.write(wav_bytes)
        try:
            with self._lock:
                self._proc.stdin.write(path + "\n")
                self._proc.stdin.flush()
                line = self._proc.stdout.readline()
            data = json.loads(line or "{}")
            return Transcript(text=(data.get("text") or "").strip(), confidence=float(data.get("conf") or 0) * 0.85, source="windows")
        except Exception as e:
            logger.info(f"Windows recognition failed: {e}")
            self._kill()
            self.available = None
            return Transcript(source="windows")
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def stop(self) -> None:
        with self._lock:
            self._kill()


class SpeechToTextEngine:
    """Runs all recognizers in parallel and fuses their results."""

    def __init__(self, use_google: bool = True, use_windows: bool = True):
        self.use_google = use_google
        self.use_windows = use_windows
        self.languages = ["en-IN", "en-US"]
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="STT")
        self.windows = WindowsSpeechServer()
        self._sr = None

    def warmup(self) -> None:
        if self.use_windows:
            self._pool.submit(self.windows.start)
        self._pool.submit(self._recognizer)

    def _recognizer(self):
        if self._sr is None:
            import speech_recognition as sr
            r = sr.Recognizer()
            r.operation_timeout = 8
            self._sr = (sr, r)
        return self._sr

    def _google(self, wav_bytes: bytes, lang: str) -> Transcript:
        sr, r = self._recognizer()
        try:
            with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
                audio = r.record(source)
            res = r.recognize_google(audio, language=lang, show_all=True)
            if isinstance(res, dict) and res.get("alternative"):
                alts = res["alternative"]
                best = alts[0]
                conf = float(best.get("confidence", 0.75))
                return Transcript(text=best.get("transcript", "").strip(), confidence=conf, source=f"google-{lang}",
                                  alternatives=[a.get("transcript", "") for a in alts[1:3]])
        except Exception as e:
            logger.info(f"Google STT ({lang}) failed: {e}")
        return Transcript(source=f"google-{lang}")

    def transcribe(self, wav_bytes: bytes) -> Transcript:
        if not wav_bytes or len(wav_bytes) < 2000:
            return Transcript()
        started = time.perf_counter()
        google_futs = []
        if self.use_google:
            google_futs = [self._pool.submit(self._google, wav_bytes, lang) for lang in self.languages]
        win_fut = self._pool.submit(self.windows.recognize, wav_bytes) if self.use_windows else None

        results: List[Transcript] = []
        if google_futs:
            done, pending = wait(google_futs, timeout=7.0, return_when=FIRST_COMPLETED)
            if pending:
                more, _ = wait(pending, timeout=0.45)
                done |= more
            results = [f.result() for f in done if f.done()]
        google_ok = [t for t in results if t.text]
        best_google = max(google_ok, key=lambda t: t.confidence + (0.06 if t.source.endswith("en-IN") else 0), default=None)
        if win_fut is not None:
            budget = 0.25 if best_google and best_google.confidence >= 0.8 else (1.2 if best_google else 6.0)
            try:
                results.append(win_fut.result(timeout=budget))
            except Exception:
                pass
        candidates = [t for t in results if t.text]
        if not candidates:
            logger.info("No speech recognized")
            return Transcript()
        best = best_google or max(candidates, key=lambda t: t.confidence)
        alts = [t.text for t in candidates if t is not best] + best.alternatives
        out = Transcript(text=best.text, confidence=best.confidence, source=best.source, alternatives=alts)
        logger.info(f"STT [{out.source} {out.confidence:.2f}] '{out.text}' in {(time.perf_counter() - started) * 1000:.0f} ms")
        return out

    def transcribe_wav(self, wav_bytes: bytes, preferred_lang: Optional[str] = None) -> str:
        return self.transcribe(wav_bytes).text

    def shutdown(self) -> None:
        self.windows.stop()
        self._pool.shutdown(wait=False, cancel_futures=True)
