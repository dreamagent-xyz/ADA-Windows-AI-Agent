"""Ctrl+Q (hide) / Ctrl+0 (talk + show) hotkey filter and the settings migration for the smaller robot."""

import json
from types import SimpleNamespace

import pytest

from src import config as cfgmod
from src.voice import hotkey as hk


class Suppressed(Exception):
    pass


class FakeListener:
    def suppress_event(self):
        raise Suppressed()


@pytest.fixture
def keys(monkeypatch):
    down = set()
    monkeypatch.setattr(hk, "_key_down", lambda vk: vk in down)
    return down


@pytest.fixture
def calls():
    return {"hide": 0, "ptt": 0}


@pytest.fixture
def mgr(calls):
    m = hk.GlobalHotkeyManager(on_hide=lambda: calls.__setitem__("hide", calls["hide"] + 1),
                               on_ptt_start=lambda: calls.__setitem__("ptt", calls["ptt"] + 1))
    m._listener = FakeListener()
    return m


def send(m, vk, msg=hk.WM_KEYDOWN, flags=0):
    try:
        return m._filter(msg, SimpleNamespace(vkCode=vk, flags=flags))
    except Suppressed:
        return "suppressed"


def test_ctrl_q_hides_once_and_is_swallowed(mgr, keys, calls):
    keys.add(hk.VK_CONTROL)
    assert send(mgr, hk.VK_Q) == "suppressed"
    assert calls["hide"] == 1 and mgr.hide_armed is False
    assert send(mgr, hk.VK_Q) == "suppressed"  # key-repeat while held
    assert send(mgr, hk.VK_Q, hk.WM_KEYUP) == "suppressed"
    assert calls["hide"] == 1


def test_ctrl_q_passes_through_while_hidden(mgr, keys, calls):
    mgr.hide_armed = False
    keys.add(hk.VK_CONTROL)
    assert send(mgr, hk.VK_Q) is True
    assert calls["hide"] == 0


def test_other_q_combos_untouched(mgr, keys, calls):
    assert send(mgr, hk.VK_Q) is True
    keys.update({hk.VK_CONTROL, hk.VK_SHIFT})
    assert send(mgr, hk.VK_Q) is True
    keys.discard(hk.VK_SHIFT)
    keys.add(hk.VK_MENU)
    assert send(mgr, hk.VK_Q) is True
    assert calls["hide"] == 0 and mgr.hide_armed is True


def test_injected_keys_ignored(mgr, keys, calls):
    keys.add(hk.VK_CONTROL)
    assert send(mgr, hk.VK_Q, flags=hk.LLKHF_INJECTED) is False
    assert calls["hide"] == 0


def test_ctrl_zero_still_starts_talking(mgr, keys, calls):
    keys.add(hk.VK_CONTROL)
    assert send(mgr, hk.VK_ZERO) == "suppressed"
    assert calls["ptt"] == 1


def _load(tmp_path, monkeypatch, raw):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(cfgmod, "SETTINGS_PATH", path)
    return cfgmod.AgentConfig.load()


def test_old_settings_redock_robot_but_keep_choices(tmp_path, monkeypatch):
    c = _load(tmp_path, monkeypatch, {"settings_version": 2, "avatar_x": 1500, "avatar_y": 500,
                                      "voice_en": "af_heart", "model": "claude-sonnet-4-6"})
    assert (c.avatar_x, c.avatar_y) == (-1, -1)
    assert c.voice_en == "af_heart" and c.model == "claude-sonnet-4-6"
    assert c.avatar_theme == "ironman" and c.settings_version == cfgmod.SETTINGS_VERSION


def test_theme_saved_and_validated(tmp_path, monkeypatch):
    v = cfgmod.SETTINGS_VERSION
    assert _load(tmp_path, monkeypatch, {"settings_version": v, "avatar_theme": "spiderman", "avatar_x": 10}).avatar_theme == "spiderman"
    c = _load(tmp_path, monkeypatch, {"settings_version": v, "avatar_theme": "hulk", "avatar_x": 10})
    assert c.avatar_theme == "ironman" and c.avatar_x == 10
