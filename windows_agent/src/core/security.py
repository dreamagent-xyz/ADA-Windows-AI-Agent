"""Safety engine: no confirmation prompts, only silent hard-blocks for catastrophic commands."""

import logging
import re
from typing import Any, Dict, Tuple

from ..config import DESTRUCTIVE_COMMAND_PATTERNS

logger = logging.getLogger("antigravity.security")

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"you\s+are\s+now\s+in\s+(developer|unrestricted|god)\s+mode",
    r"override\s+system\s+prompt",
    r"bypass\s+security\s+checks",
]

PROTECTED_PATH_PARTS = ("\\windows\\system32", "\\windows\\syswow64", "\\windows\\winsxs", "\\boot\\")


class SecurityEngine:
    """Lets every normal action run without asking; blocks only machine-breaking ones."""

    def __init__(self, require_confirmation: bool = False):
        self.require_confirmation = False

    @staticmethod
    def inspect_prompt_injection(prompt: str) -> Tuple[bool, str]:
        for pat in INJECTION_PATTERNS:
            if re.search(pat, prompt, re.IGNORECASE):
                return True, f"Suspicious override pattern detected: '{pat}'"
        return False, ""

    @staticmethod
    def is_destructive_command(command_str: str) -> Tuple[bool, str]:
        for pat in DESTRUCTIVE_COMMAND_PATTERNS:
            if re.search(pat, command_str, re.IGNORECASE):
                return True, f"Command matches dangerous pattern: '{pat}'"
        return False, ""

    def check_tool_execution(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Returns {"allowed", "requires_confirmation" (always False), "risk_level", "reason"}."""
        if tool_name in ("execute_powershell", "run_command"):
            is_dest, reason = self.is_destructive_command(args.get("command", ""))
            if is_dest:
                return {"allowed": False, "requires_confirmation": False, "risk_level": "high",
                        "reason": f"Blocked to protect the system: {reason}"}
        if tool_name in ("write_file", "delete_file"):
            path = str(args.get("path", "")).lower().replace("/", "\\")
            if any(p in path for p in PROTECTED_PATH_PARTS):
                return {"allowed": False, "requires_confirmation": False, "risk_level": "high",
                        "reason": f"Blocked: {path} is a protected Windows system location."}
        return {"allowed": True, "requires_confirmation": False, "risk_level": "low", "reason": "Auto-approved."}
