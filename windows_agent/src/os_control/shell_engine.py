"""PowerShell and CMD Terminal Execution Engine.
Executes Windows terminal workflows asynchronously with output capture and error handling.
"""

import asyncio
import logging
import os
import subprocess
from typing import Any, Dict, Optional

logger = logging.getLogger("antigravity.shell")

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class ShellEngine:
    """Manages execution of PowerShell and Windows Command Prompt commands."""

    def __init__(self, default_timeout: float = 30.0):
        self.default_timeout = default_timeout

    def run_powershell(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """Executes a PowerShell script or command synchronously."""
        timeout_val = timeout or self.default_timeout
        full_cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-Command", command
        ]

        try:
            res = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=timeout_val,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
            )
            return {
                "success": res.returncode == 0,
                "exit_code": res.returncode,
                "stdout": res.stdout.strip(),
                "stderr": res.stderr.strip(),
                "timed_out": False
            }
        except subprocess.TimeoutExpired:
            logger.warning(f"PowerShell command timed out after {timeout_val}s: {command[:80]}")
            return {
                "success": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Command execution timed out after {timeout_val} seconds.",
                "timed_out": True
            }
        except Exception as e:
            logger.error(f"PowerShell execution error: {e}")
            return {
                "success": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": str(e),
                "timed_out": False
            }

    async def arun_powershell(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """Asynchronously executes a PowerShell command without blocking the UI thread."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.run_powershell, command, cwd, timeout)

    def run_cmd(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """Executes a Windows CMD command."""
        timeout_val = timeout or self.default_timeout
        try:
            res = subprocess.run(
                ["cmd.exe", "/c", command],
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=timeout_val,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
            )
            return {
                "success": res.returncode == 0,
                "exit_code": res.returncode,
                "stdout": res.stdout.strip(),
                "stderr": res.stderr.strip(),
                "timed_out": False
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"CMD command timed out after {timeout_val} seconds.",
                "timed_out": True
            }
        except Exception as e:
            return {
                "success": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": str(e),
                "timed_out": False
            }

