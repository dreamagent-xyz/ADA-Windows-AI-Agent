"""Instant local handling of very common one-clause commands (no AI round-trip)."""

import datetime
import re
from typing import Any, Dict, Optional

_OPEN = re.compile(r"^(?:please\s+|can you\s+|hey\s+\w+\s+)?(?:open|launch|start|run)\s+(?:the\s+|my\s+)?(.+?)(?:\s+app(?:lication)?)?(?:\s+please)?[.!?]*$", re.I)
_MULTI = re.compile(r"\b(and|then|after|search|send|type|write|message|play|find|with|to|for|in)\b|,", re.I)
_URL = re.compile(r"^[\w-]+(\.[\w-]+)+(/\S*)?$", re.I)
_YT = re.compile(r"^(?:please\s+)?play\s+(.+?)\s+on\s+youtube[.!?]*$", re.I)
_TIME = re.compile(r"^(?:hey\s+\w+\s+)?(?:what(?:'s| is)\s+the\s+time(?:\s+now)?|what\s+time\s+is\s+it(?:\s+now)?|tell me the time)[.!?]*$", re.I)
_DATE = re.compile(r"^(?:what(?:'s| is)\s+(?:the\s+|today's\s+)?date(?:\s+today)?|what\s+day\s+is\s+(?:it|today))[.!?]*$", re.I)
_MEDIA = [
    (re.compile(r"^(?:turn\s+(?:the\s+)?volume\s+up|volume\s+up|increase\s+(?:the\s+)?volume|louder)[.!?]*$", re.I), "volume_up"),
    (re.compile(r"^(?:turn\s+(?:the\s+)?volume\s+down|volume\s+down|decrease\s+(?:the\s+)?volume|lower\s+(?:the\s+)?volume|quieter)[.!?]*$", re.I), "volume_down"),
    (re.compile(r"^(?:mute|unmute)(?:\s+(?:the\s+)?(?:volume|sound|audio))?[.!?]*$", re.I), "mute"),
    (re.compile(r"^(?:next\s+(?:song|track|video)|skip(?:\s+(?:this\s+)?(?:song|track))?)[.!?]*$", re.I), "next"),
    (re.compile(r"^(?:previous\s+(?:song|track|video))[.!?]*$", re.I), "previous"),
    (re.compile(r"^(?:pause|resume)(?:\s+(?:the\s+)?(?:music|song|video|playback))?[.!?]*$", re.I), "play_pause"),
]


def match(text: str, launcher=None) -> Optional[Dict[str, Any]]:
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t or len(t) > 80:
        return None
    now = datetime.datetime.now()
    if _TIME.match(t):
        return {"answer": f"It's {now.strftime('%I:%M %p').lstrip('0')}."}
    if _DATE.match(t):
        return {"answer": f"Today is {now.strftime('%A, %B')} {now.day}, {now.year}."}
    for pat, action in _MEDIA:
        if pat.match(t):
            return {"tool": "media_control", "args": {"action": action}}
    m = _YT.match(t)
    if m and not _MULTI.search(m.group(1)):
        return {"tool": "play_youtube", "args": {"query": m.group(1)}}
    m = _OPEN.match(t)
    if not m:
        return None
    name = m.group(1).strip()
    if _MULTI.search(name) or len(name.split()) > 3 or re.search(r"\d", name):
        return None
    if _URL.match(name):
        return {"tool": "open_url", "args": {"url": name}}
    if launcher is not None and launcher.resolve(name):
        return {"tool": "launch_application", "args": {"app_name": name}}
    return None
