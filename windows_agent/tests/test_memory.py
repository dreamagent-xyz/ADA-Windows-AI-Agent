"""Unit tests for SQLite Persistent Memory."""

import os
import pytest
from src.core.memory import MemoryEngine


def test_memory_engine(tmp_path):
    db_file = tmp_path / "test_memory.sqlite"
    mem = MemoryEngine(db_path=db_file)

    # Sessions
    s_id = mem.create_session("Test Session")
    assert s_id is not None

    # Messages
    mem.add_message(s_id, "user", "What is the weather?")
    mem.add_message(s_id, "assistant", "It is 25 degrees.", tool_calls=[{"name": "check_weather"}])

    history = mem.get_history(s_id)
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"
    assert len(history[1]["tool_calls"]) == 1

    # Tasks
    t_id = mem.create_task("Open Chrome and check email", session_id=s_id, plan_steps=["Launch Chrome", "Navigate to Gmail"])
    assert t_id is not None

    mem.update_task(t_id, "completed", result="Successfully navigated to Gmail")
    tasks = mem.list_recent_tasks(limit=5)
    assert len(tasks) >= 1
    assert tasks[0]["goal"] == "Open Chrome and check email"
    assert tasks[0]["status"] == "completed"

    # Preferences
    mem.set_preference("voice_speed", 1.1)
    val = mem.get_preference("voice_speed")
    assert val == 1.1

