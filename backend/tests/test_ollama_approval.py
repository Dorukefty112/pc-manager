"""AI asistan: riskli tool cagrilari icin kullanici onayi."""
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from main import app
from routers import ollama, tools

client = TestClient(app)


def _headers():
    res = client.post("/api/auth/login", json={"password": "pcmanager"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


class _FakeStream:
    def __init__(self, lines):
        self.status_code = 200
        self._lines = lines

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def aread(self):
        return b""

    async def aiter_lines(self):
        for line in self._lines:
            yield line


class _FakeOllama:
    """Ilk turda verilen tool'u ister, sonraki turda metinle cevap verir."""

    def __init__(self, tool_name, tool_args):
        self.calls = 0
        self.tool_name = tool_name
        self.tool_args = tool_args
        self.payloads = []

    def __call__(self, *a, **kw):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def stream(self, method, url, json=None, timeout=None):
        self.payloads.append(json)
        self.calls += 1
        if self.calls == 1:
            msg = {"message": {"content": "", "tool_calls": [
                {"function": {"name": self.tool_name, "arguments": self.tool_args}}]}}
        else:
            msg = {"message": {"content": "tamam"}}
        import json as j
        return _FakeStream([j.dumps(msg)])


@pytest.fixture
def fake(monkeypatch):
    executed = []

    def fake_execute(name, args):
        executed.append((name, args))
        return json.dumps({"ok": True})

    monkeypatch.setattr(ollama, "execute_tool", fake_execute)

    def make(tool_name, tool_args, approval=True):
        fo = _FakeOllama(tool_name, tool_args)
        monkeypatch.setattr(ollama.httpx, "AsyncClient", fo)
        monkeypatch.setattr(ollama, "approval_enabled", lambda: approval)
        return fo, executed

    yield make
    ollama.PENDING_APPROVALS.clear()


def _events(text):
    out = []
    for line in text.splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            out.append(json.loads(line[6:]))
    return out


def _decide_when_pending(headers, approved):
    """Stream onay beklerken arka planda karari gonderir."""
    result = {}

    def run():
        deadline = time.time() + 10
        while time.time() < deadline:
            if ollama.PENDING_APPROVALS:
                aid = next(iter(ollama.PENDING_APPROVALS))
                res = client.post(f"/api/ollama/approve/{aid}", json={"approved": approved}, headers=headers)
                result["status"] = res.status_code
                return
            time.sleep(0.02)

    t = threading.Thread(target=run)
    t.start()
    return t, result


def _chat(headers):
    return client.post("/api/ollama/chat/stream", headers=headers,
                       json={"messages": [{"role": "user", "content": "x"}]})


def test_risky_tool_rejected_is_not_executed(fake):
    _, executed = fake("exec_command", {"command": "rm -rf /tmp/x"})
    h = _headers()
    t, result = _decide_when_pending(h, approved=False)
    res = _chat(h)
    t.join()
    assert result["status"] == 200
    events = _events(res.text)
    types = [e.get("type") for e in events]
    assert "approval_required" in types
    assert next(e for e in events if e.get("type") == "approval_result")["approved"] is False
    assert executed == []
    tool_result = next(e for e in events if e.get("type") == "tool_result")
    assert "onaylamadi" in tool_result["result"]["error"]


def test_risky_tool_approved_runs(fake):
    _, executed = fake("write_file", {"path": "/tmp/a", "content": "b"})
    h = _headers()
    t, result = _decide_when_pending(h, approved=True)
    res = _chat(h)
    t.join()
    assert result["status"] == 200
    assert executed == [("write_file", {"path": "/tmp/a", "content": "b"})]
    assert any(e.get("type") == "approval_result" and e["approved"] for e in _events(res.text))


def test_approval_disabled_runs_without_card(fake):
    _, executed = fake("exec_command", {"command": "uptime"}, approval=False)
    res = _chat(_headers())
    assert executed == [("exec_command", {"command": "uptime"})]
    assert not any(e.get("type") == "approval_required" for e in _events(res.text))


def test_read_only_tool_needs_no_approval(fake):
    _, executed = fake("get_cpu", {})
    res = _chat(_headers())
    assert executed == [("get_cpu", {})]
    assert not any(e.get("type") == "approval_required" for e in _events(res.text))


def test_approval_timeout_counts_as_reject(fake, monkeypatch):
    _, executed = fake("power", {"action": "shutdown"})
    monkeypatch.setattr(ollama, "APPROVAL_TIMEOUT", 0.1)
    original = ollama.wait_for_approval
    monkeypatch.setattr(ollama, "wait_for_approval", lambda aid: original(aid, timeout=0.1))
    res = _chat(_headers())
    assert executed == []
    assert any(e.get("type") == "approval_result" and e["approved"] is False for e in _events(res.text))
    assert ollama.PENDING_APPROVALS == {}


def test_approve_unknown_id_404():
    res = client.post("/api/ollama/approve/yok", json={"approved": True}, headers=_headers())
    assert res.status_code == 404


def test_approve_requires_auth():
    res = client.post("/api/ollama/approve/yok", json={"approved": True})
    assert res.status_code == 401


def test_approve_other_user_404():
    import asyncio

    async def make():
        return ollama.register_approval("baska-kullanici", "exec_command", {})

    aid = asyncio.run(make())
    try:
        res = client.post(f"/api/ollama/approve/{aid}", json={"approved": True}, headers=_headers())
        assert res.status_code == 404
        assert ollama.PENDING_APPROVALS[aid]["approved"] is None
    finally:
        ollama.PENDING_APPROVALS.clear()


@pytest.mark.parametrize("name,args,expected", [
    ("exec_command", {"command": "ls"}, True),
    ("write_file", {}, True),
    ("power", {"action": "reboot"}, True),
    ("kill_process", {"pid": 1}, True),
    ("manage_service", {"name": "x", "action": "stop"}, True),
    ("playbook_run", {}, True),
    ("firewall_native_add_rule", {}, True),
    ("docker_action", {"action": "stop", "container": "a"}, True),
    ("docker_action", {"action": "logs", "container": "a"}, False),
    ("firewall", {}, False),
    ("firewall", {"action": "rules"}, False),
    ("firewall", {"action": "disable"}, True),
    ("cron", {"action": "list"}, False),
    ("cron", {"action": "add"}, True),
    ("settings", {"action": "get"}, False),
    ("settings", {"action": "update", "values": {}}, True),
    ("windows", {"what": "processes"}, False),
    ("windows", {"what": "command", "command": "x"}, True),
    ("get_cpu", {}, False),
    ("web_fetch", {"url": "http://x"}, False),
    ("read_file", {"path": "/etc/hostname"}, False),
])
def test_needs_approval(name, args, expected):
    assert tools.needs_approval(name, args) is expected


def test_every_state_changing_tool_is_classified():
    # Yeni bir tool eklendiginde siniflandirmayi unutmamak icin
    known_safe = {
        "get_deprem", "web_search", "web_fetch", "system_summary", "speedtest", "updates",
        "get_cpu", "get_memory", "get_disk", "get_processes", "get_services", "get_network",
        "get_temperature", "get_logs", "list_files", "read_file", "firewall_native_status",
        "firewall_native_list_rules", "playbook_list", "docker_list",
    }
    classified = tools.ALWAYS_APPROVE | set(tools.READ_ONLY_ACTIONS) | known_safe
    assert set(tools.TOOLS) <= classified


def test_ai_cannot_disable_approval_or_touch_password():
    r = json.loads(tools.tool_settings({"action": "update", "values": {"ollama": {"require_tool_approval": False}}}))
    assert "degistirilemez" in r["error"]
    r = json.loads(tools.tool_settings({"action": "update", "values": {"_password_hash": "x"}}))
    assert "degistirilemez" in r["error"]


def test_settings_get_redacts_secrets():
    out = tools._redact_secrets({"email": {"smtp_password": "gizli", "smtp_user": "u"},
                                 "telegram": {"bot_token": "t", "chat_id": "1"},
                                 "firms": {"api_key": ""}})
    assert out["email"] == {"smtp_password": "***", "smtp_user": "u"}
    assert out["telegram"] == {"bot_token": "***", "chat_id": "1"}
    assert out["firms"] == {"api_key": ""}


def test_default_config_has_approval_on():
    from routers.settings import DEFAULT_CONFIG
    assert DEFAULT_CONFIG["ollama"]["require_tool_approval"] is True
