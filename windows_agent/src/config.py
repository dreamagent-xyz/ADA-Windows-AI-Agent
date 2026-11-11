"""Application paths, constants and persistent user settings."""

import json
import logging
import os
import sys
import threading
from dataclasses import asdict, dataclass, fields
from pathlib import Path

APP_NAME = "ADA Desktop Agent"
ASSISTANT_NAME = "ADA"
APP_VERSION = "2.1.0"
APP_ID = "Antigravity.ADA.DesktopAgent"

APP_DIR = Path(os.getenv("LOCALAPPDATA", Path.home())) / "AntigravityAgent"
DATA_DIR = APP_DIR / "data"
LOGS_DIR = APP_DIR / "logs"
AUDIO_CACHE_DIR = APP_DIR / "audio_cache"
for _d in (APP_DIR, DATA_DIR, LOGS_DIR, AUDIO_CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "agent_memory.sqlite"
SETTINGS_PATH = DATA_DIR / "settings.json"
APP_CACHE_PATH = DATA_DIR / "app_index.json"

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
ASSETS_DIR = ROOT_DIR / "assets"
AVATAR_WEB_DIR = SRC_DIR / "ui" / "avatar_web"
KOKORO_DIR = ASSETS_DIR / "kokoro"
KOKORO_MODEL = KOKORO_DIR / "kokoro-v1.0.int8.onnx"
KOKORO_VOICES = KOKORO_DIR / "voices-v1.0.bin"
IS_FROZEN = getattr(sys, "frozen", False) or (ROOT_DIR / ".bundled").exists()

BASE_API_URL = os.getenv("ANTIGRAVITY_BASE_URL", "https://daily-cloudcode-pa.googleapis.com/v1internal")
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"

DEFAULT_MODEL = "gemini-3.8-flash-low"
AVAILABLE_MODELS = [
    "gemini-3.8-flash-high",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-low",
    "claude-sonnet-4-6",
    "claude-opus-4-6-thinking",
    "gpt-oss-120b-medium",
    "gemini-3-flash",
    "gemini-2.5-flash",
]

VOICES = {
    "am_puck": "Puck (friendly, young male)",
    "am_michael": "Michael (warm male)",
    "am_fenrir": "Fenrir (deep, calm male)",
    "bm_george": "George (British male)",
    "af_heart": "Heart (warm female)",
    "af_nicole": "Nicole (soft female)",
    "af_bella": "Bella (bright female)",
}
DEFAULT_VOICE_HI = "hf_alpha"
DEFAULT_VOICE_EN = "am_puck"
SETTINGS_VERSION = 3

AVATAR_THEMES = {
    "ironman": "Red & gold armour (Iron Man style)",
    "spiderman": "Red & blue web suit (Spider-Man style)",
}
DEFAULT_AVATAR_THEME = "ironman"

HOTKEY_PUSH_TO_TALK = "ctrl+0"
HOTKEY_HIDE = "ctrl+q"
HOTKEY_EMERGENCY_STOP = "esc"

LOCAL_API_HOST = "127.0.0.1"
LOCAL_API_PORT = 8000

DESTRUCTIVE_COMMAND_PATTERNS = [
    r"format(\.com)?\s+[a-zA-Z]:",
    r"\bdiskpart\b",
    r"del\s+/[fqs\s/]+\s*[a-zA-Z]:\\(\*|windows|program files)",
    r"rmdir\s+/[sq\s/]+\s*[a-zA-Z]:\\(windows|program files|users)?\s*$",
    r"Remove-Item\s+.*-Recurse.*[a-zA-Z]:\\(Windows|System32|Program Files)",
    r"Remove-Item\s+.*[a-zA-Z]:\\\s*-Recurse",
    r"reg\s+delete\s+HK(LM|CR)",
    r"\bbcdedit\b",
    r"vssadmin\s+delete\s+shadows",
    r"cipher\s+/w",
    r"Clear-Disk|Format-Volume|Initialize-Disk",
]

logger = logging.getLogger("antigravity.config")


@dataclass
class AgentConfig:
    """Runtime configuration persisted to settings.json."""
    model: str = DEFAULT_MODEL
    voice_en: str = DEFAULT_VOICE_EN
    voice_hi: str = DEFAULT_VOICE_HI
    voice_speed: float = 1.05
    voice_volume: float = 1.0
    voice_enabled: bool = True
    push_to_talk_hotkey: str = HOTKEY_PUSH_TO_TALK
    emergency_stop_hotkey: str = HOTKEY_EMERGENCY_STOP
    max_steps_per_task: int = 20
    auto_execute_safe_tools: bool = True
    require_confirmation_for_sensitive: bool = False
    stream_response: bool = True
    local_server_enabled: bool = False
    local_server_port: int = LOCAL_API_PORT
    api_timeout_seconds: float = 60.0
    avatar_enabled: bool = True
    avatar_wander: bool = True
    avatar_follow_cursor: bool = True
    avatar_backdrop: bool = False
    avatar_theme: str = DEFAULT_AVATAR_THEME
    avatar_x: int = -1
    avatar_y: int = -1
    end_of_speech_ms: int = 850
    mic_sensitivity: float = 1.0
    stt_google: bool = True
    stt_windows: bool = True
    start_with_windows: bool = True
    show_panel_on_start: bool = True
    first_run_done: bool = False
    settings_version: int = SETTINGS_VERSION

    def save(self) -> None:
        with _save_lock:
            try:
                SETTINGS_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
            except Exception as e:
                logger.warning(f"Could not save settings: {e}")

    @classmethod
    def load(cls) -> "AgentConfig":
        cfg = cls()
        try:
            if SETTINGS_PATH.is_file():
                raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                names = {f.name for f in fields(cls)}
                cfg.settings_version = 1
                for k, v in raw.items():
                    if k in names:
                        setattr(cfg, k, v)
        except Exception as e:
            logger.warning(f"Could not load settings, using defaults: {e}")
        if cfg.settings_version < 2:
            cfg.voice_en, cfg.model = DEFAULT_VOICE_EN, DEFAULT_MODEL
        if cfg.settings_version < 3:
            cfg.avatar_x = cfg.avatar_y = -1  # the robot window got much smaller: re-dock it in the corner
        cfg.settings_version = SETTINGS_VERSION
        if cfg.voice_en not in VOICES:
            cfg.voice_en = DEFAULT_VOICE_EN
        if cfg.avatar_theme not in AVATAR_THEMES:
            cfg.avatar_theme = DEFAULT_AVATAR_THEME
        cfg.require_confirmation_for_sensitive = False
        return cfg


_save_lock = threading.Lock()
config = AgentConfig.load()
