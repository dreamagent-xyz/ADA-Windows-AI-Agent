"""Agent loop: streaming speech, autonomous tool use, one-shot fast path, stop, errors."""

import httpx
import pytest

from src.core.agent import DesktopAgent, friendly_error
from src.core.memory import MemoryEngine
from src.core.security import SecurityEngine


def text_chunk(t, thought=False):
    part = {"text": t}
    if thought:
        part["thought"] = True
    return {"response": {"candidates": [{"content": {"parts": [part]}}]}}


def call_chunk(name, args):
    return {"response": {"candidates": [{"content": {"parts": [{"functionCall": {"name": name, "args": args}, "thoughtSignature": "sig"}]}}]}}


class FakeTM:
    def __init__(self, signed_in=True):
        self.access_token = "tok" if signed_in else None
        self.refresh_token = None
        self.user_email = None


class FakeClient:
    def __init__(self, turns, signed_in=True, error=None):
        self.turns = list(turns)
        self.calls = []
        self.error = error
        self.token_manager = FakeTM(signed_in)

    def stream_generate_content(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        for chunk in self.turns.pop(0):
            yield chunk


class FakeLauncher:
    def __init__(self, apps=()):
        self.apps = set(apps)

    def resolve(self, name):
        return name if name.lower() in self.apps else None


class FakeWin32:
    def get_active_window(self):
        return {"title": "Desktop", "hwnd": 1}


class FakeTools:
    final_capable = {"whatsapp_send_message", "launch_application", "media_control"}

    def __init__(self, results=None, apps=()):
        self.results = results or {}
        self.executed = []
        self.launcher = FakeLauncher(apps)
        self.win32 = FakeWin32()

    def function_declarations(self):
        return [{"name": n} for n in sorted(self.final_capable)]

    def execute_tool(self, name, args):
        self.executed.append((name, dict(args)))
        return self.results.get(name, {"success": True, "summary": f"{name} done."})


def make_agent(tmp_path, client, tools=None):
    agent = DesktopAgent(client=client, tool_registry=tools or FakeTools(), memory=MemoryEngine(db_path=tmp_path / "m.sqlite"),
                         security=SecurityEngine())
    said = []
    agent.on_say = said.append
    return agent, said


def test_one_shot_skill_finishes_without_second_ai_call(tmp_path):
    client = FakeClient([[text_chunk("Sure, sending it now. "),
                          call_chunk("whatsapp_send_message", {"contact": "Ghar", "message": "Hello", "is_final_step": True})]])
    tools = FakeTools({"whatsapp_send_message": {"success": True, "summary": 'Sent "Hello" to Ghar on WhatsApp.'}})
    agent, said = make_agent(tmp_path, client, tools)
    reply = agent.execute_instruction("Open WhatsApp, search Ghar and send Hello")
    assert len(client.calls) == 1
    assert tools.executed == [("whatsapp_send_message", {"contact": "Ghar", "message": "Hello", "is_final_step": True})]
    assert said == ["Sure, sending it now.", 'Sent "Hello" to Ghar on WhatsApp.']
    assert "Ghar" in reply
    assert agent.is_busy() is False


def test_multi_step_sends_tool_results_back_and_speaks_final_text(tmp_path):
    client = FakeClient([[call_chunk("launch_application", {"app_name": "notepad"})],
                         [text_chunk("Notepad is open "), text_chunk("and ready.")]])
    agent, said = make_agent(tmp_path, client)
    reply = agent.execute_instruction("open notepad and get ready")
    assert len(client.calls) == 2
    last_turn = client.calls[1]["contents"][-1]
    assert last_turn["role"] == "user"
    assert last_turn["parts"][0]["functionResponse"]["name"] == "launch_application"
    model_turn = client.calls[1]["contents"][-2]
    assert model_turn["role"] == "model" and model_turn["parts"][0]["thoughtSignature"] == "sig"
    assert said == ["Notepad is open and ready."]
    assert reply == "Notepad is open and ready."


def test_sentences_are_spoken_while_streaming_and_thoughts_are_silent(tmp_path):
    client = FakeClient([[text_chunk("planning secretly", thought=True), text_chunk("The capital of France is Paris. It"),
                          text_chunk(" is lovely in spring.")]])
    agent, said = make_agent(tmp_path, client)
    agent.execute_instruction("what is the capital of france")
    assert said == ["The capital of France is Paris.", "It is lovely in spring."]


def test_quick_intent_runs_without_ai(tmp_path):
    client = FakeClient([])
    tools = FakeTools({"launch_application": {"success": True, "summary": "Opened notepad."}}, apps=["notepad"])
    agent, said = make_agent(tmp_path, client, tools)
    assert agent.execute_instruction("Open Notepad") == "Opened notepad."
    assert client.calls == []
    assert said == ["Opened notepad."]
    assert agent.execute_instruction("what time is it").startswith("It's ")


def test_not_signed_in_asks_for_google_account(tmp_path):
    client = FakeClient([], signed_in=False)
    agent, said = make_agent(tmp_path, client)
    flagged = []
    agent.on_auth_required = lambda: flagged.append(True)
    reply = agent.execute_instruction("tell me a joke")
    assert "Google account" in reply and flagged == [True] and said == [reply]
    assert client.calls == []


def test_network_error_is_spoken_friendly(tmp_path):
    client = FakeClient([], error=httpx.ConnectError("boom"))
    agent, said = make_agent(tmp_path, client)
    reply = agent.execute_instruction("tell me a joke")
    assert "internet" in reply and said == [reply]
    assert agent.is_busy() is False


def test_stop_interrupts_task(tmp_path):
    client = FakeClient([[text_chunk("First sentence here. "), text_chunk("Second sentence here.")]])
    agent, said = make_agent(tmp_path, client)
    agent.on_say = lambda t: (said.append(t), agent.stop())
    reply = agent.execute_instruction("talk to me")
    assert reply == "Okay, I stopped."
    assert said == ["First sentence here."]


def test_destructive_powershell_is_blocked_silently(tmp_path):
    client = FakeClient([[call_chunk("execute_powershell", {"command": "format C:"})], [text_chunk("I can't do that.")]])
    tools = FakeTools()
    agent, _ = make_agent(tmp_path, client, tools)
    agent.execute_instruction("wipe my drive")
    assert tools.executed == []
    resp = client.calls[1]["contents"][-1]["parts"][0]["functionResponse"]["response"]
    assert resp["success"] is False


def test_history_alternates_roles(tmp_path):
    client = FakeClient([[text_chunk("Hi there.")], [text_chunk("Again.")]])
    agent, _ = make_agent(tmp_path, client)
    agent.execute_instruction("hello")
    agent.execute_instruction("hello again")
    contents = client.calls[1]["contents"]
    assert [c["role"] for c in contents] == ["user", "model", "user"]


@pytest.mark.parametrize("err,needle", [(Exception("API error 401: x"), "sign-in"), (Exception("API error 429"), "too many"),
                                        (Exception("weird"), "went wrong")])
def test_friendly_error_messages(err, needle):
    assert needle in friendly_error(err)
