"""Unit tests for OS Control: Win32, UIA, Shell, Filesystem, and Launcher."""

import os
import pytest
from src.os_control.win32_engine import Win32Engine
from src.os_control.uia_engine import UIAEngine
from src.os_control.shell_engine import ShellEngine
from src.os_control.filesystem import FilesystemEngine
from src.os_control.app_launcher import AppLauncher
from src.os_control.tools import ToolRegistry


def test_win32_enum_windows():
    engine = Win32Engine()
    windows = engine.enum_windows()
    assert isinstance(windows, list)
    # On Windows interactive session there should be open windows
    if windows:
        w = windows[0]
        assert "hwnd" in w
        assert "title" in w
        assert "pid" in w


def test_shell_engine_powershell():
    shell = ShellEngine()
    res = shell.run_powershell("Write-Output 'Antigravity_Test_OK'")
    assert res["success"] is True
    assert "Antigravity_Test_OK" in res["stdout"]


def test_filesystem_engine(tmp_path):
    fs = FilesystemEngine()
    test_file = tmp_path / "test_doc.txt"

    # Write
    w_res = fs.write_file(str(test_file), "Hello Antigravity Desktop!")
    assert w_res["success"] is True

    # Read
    r_res = fs.read_file(str(test_file))
    assert r_res["success"] is True
    assert r_res["content"] == "Hello Antigravity Desktop!"

    # List
    l_res = fs.list_dir(str(tmp_path))
    assert l_res["success"] is True
    assert l_res["count"] >= 1

    # Search
    s_res = fs.search_files("*.txt", str(tmp_path))
    assert s_res["success"] is True
    assert s_res["count"] >= 1

    # Delete
    d_res = fs.delete_file(str(test_file))
    assert d_res["success"] is True
    assert not test_file.exists()


def test_app_launcher():
    launcher = AppLauncher(auto_index=False)
    results = launcher.search_apps("note")
    assert any("notepad" in r["name"] for r in results)


def test_tool_registry():
    reg = ToolRegistry()
    schemas = reg.get_openai_tools()
    assert len(schemas) >= 10
    names = [s["function"]["name"] for s in schemas]
    assert "get_active_window" in names
    assert "inspect_window_ui" in names
    assert "execute_powershell" in names
    assert "launch_application" in names

