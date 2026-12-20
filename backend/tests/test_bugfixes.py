"""Paket kurulum komutu, kurulum şifresi, dosya yükleme/arama/arşiv ve asistan onay adımı."""
import asyncio
import io
import json
import os
import zipfile

import pytest
from fastapi.testclient import TestClient

import auth
from main import app
from routers import ollama, playbooks, tools
from routers import auth as auth_router
from routers import files as files_router

client = TestClient(app, raise_server_exceptions=False)


def _h():
    tok = client.post("/api/auth/login", json={"password": "pcmanager"}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


# --- playbook paket adımı -------------------------------------------------

@pytest.mark.parametrize("pm,action,expected", [
    ("apt", "install", ["apt-get", "install", "-y", "htop"]),
    ("dnf", "remove", ["dnf", "remove", "-y", "htop"]),
    ("yum", "install", ["yum", "install", "-y", "htop"]),
    ("pacman", "install", ["pacman", "-S", "--noconfirm", "htop"]),
    ("pacman", "remove", ["pacman", "-R", "--noconfirm", "htop"]),
    ("zypper", "install", ["zypper", "--non-interactive", "install", "htop"]),
    ("pkg", "remove", ["pkg", "uninstall", "-y", "htop"]),
])
def test_package_cmd_per_manager(pm, action, expected):
    assert playbooks._package_cmd(pm, action, "htop") == expected


def test_package_cmd_multiple_names():
    assert playbooks._package_cmd("apt", "install", "htop  curl") == ["apt-get", "install", "-y", "htop", "curl"]


@pytest.mark.parametrize("name", ["", "   ", "--allow-unauthenticated", "-y", "a;rm -rf /", "$(id)"])
def test_package_cmd_rejects_bad_names(name):
    with pytest.raises(ValueError):
        playbooks._package_cmd("apt", "install", name)


def test_package_cmd_rejects_unknown_action_and_manager():
    with pytest.raises(ValueError):
        playbooks._package_cmd("apt", "purge-everything", "htop")
    with pytest.raises(ValueError):
        playbooks._package_cmd("brew", "install", "htop")


# --- kurulum şifresi ------------------------------------------------------

@pytest.fixture
def fresh_setup(monkeypatch):
    monkeypatch.setenv("PCMANAGER_PASSWORD_HASH", "x")
    monkeypatch.delenv("PCMANAGER_PASSWORD_HASH")
    state = [auth.CONFIG_PATH, auth.SESSIONS_PATH]
    saved = {p: (p.read_text() if p.exists() else None) for p in state}
    for p in state:
        p.unlink(missing_ok=True)
    auth_router._failures.clear()
    yield
    for p, content in saved.items():
        if content is None:
            p.unlink(missing_ok=True)
        else:
            p.write_text(content)
    auth_router._failures.clear()


@pytest.mark.parametrize("body", [{}, {"password": ""}, {"password": "   "}, {"password": "abc"}, {"password": 12345678}])
def test_setup_rejects_empty_or_short_password(fresh_setup, body):
    r = client.post("/api/setup", json={"site_name": "X", **body})
    assert r.status_code == 400
    assert client.get("/api/setup").json()["completed"] is False


def test_setup_accepts_valid_password(fresh_setup):
    assert client.post("/api/setup", json={"password": "uzun-sifre", "site_name": "X"}).status_code == 200
    assert client.post("/api/auth/login", json={"password": "uzun-sifre"}).status_code == 200


# --- dosyalar --------------------------------------------------------------

def test_upload_streams_in_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(files_router, "UPLOAD_CHUNK_BYTES", 1024)
    data = os.urandom(10 * 1024 + 17)
    files = {"file": ("veri.bin", io.BytesIO(data), "application/octet-stream")}
    r = client.post(f"/api/files/upload?dest={tmp_path}", headers=_h(), files=files)
    assert r.status_code == 200
    assert (tmp_path / "veri.bin").read_bytes() == data
    # geçici dosya geride kalmamalı
    assert [p.name for p in tmp_path.iterdir()] == ["veri.bin"]


def test_upload_overwrites_existing_file(tmp_path):
    (tmp_path / "a.txt").write_text("eski")
    files = {"file": ("a.txt", io.BytesIO(b"yeni"), "text/plain")}
    assert client.post(f"/api/files/upload?dest={tmp_path}", headers=_h(), files=files).status_code == 200
    assert (tmp_path / "a.txt").read_text() == "yeni"


def test_search_stops_exactly_at_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(files_router, "MAX_SEARCH_RESULTS", 5)
    for i in range(12):
        (tmp_path / f"eslesen-{i}.txt").write_text("x")
    r = client.get(f"/api/files/search?q=eslesen&root={tmp_path}", headers=_h())
    assert r.status_code == 200
    assert len(r.json()) == 5


def test_zip_archive_does_not_follow_symlinks(tmp_path):
    secret_dir = tmp_path / "gizli"
    secret_dir.mkdir()
    (secret_dir / "sir.txt").write_text("parola")
    src = tmp_path / "kaynak"
    src.mkdir()
    (src / "normal.txt").write_text("merhaba")
    (src / "bos").mkdir()
    os.symlink(secret_dir / "sir.txt", src / "dosya-link")
    os.symlink(secret_dir, src / "dizin-link")
    dest = tmp_path / "out.zip"
    r = client.post("/api/files/archive", headers=_h(), json={"paths": [str(src)], "dest": str(dest)})
    assert r.status_code == 200
    with zipfile.ZipFile(dest) as zf:
        names = set(zf.namelist())
        assert "kaynak/normal.txt" in names
        assert "kaynak/bos/" in names
        assert not any("link" in n or "sir" in n for n in names)


# --- asistan onay adımı ----------------------------------------------------

def test_requires_confirmation_classification():
    assert tools.requires_confirmation("exec_command", {"command": "ls"})
    assert tools.requires_confirmation("write_file", {"path": "/tmp/x"})
    assert tools.requires_confirmation("power", {"action": "reboot"})
    assert tools.requires_confirmation("manage_service", {"name": "x", "action": "restart"})
    assert not tools.requires_confirmation("manage_service", {"name": "x", "action": "status"})
    assert not tools.requires_confirmation("manage_service", {"name": "x"})
    assert tools.requires_confirmation("settings", {"action": "update", "values": {}})
    assert not tools.requires_confirmation("settings", {"action": "get"})
    assert tools.requires_confirmation("cron", {"action": "add"})
    assert tools.requires_confirmation("firewall", {"action": "disable"})
    assert not tools.requires_confirmation("firewall", {})
    assert tools.requires_confirmation("windows", {"what": "command", "command": "x"})
    assert tools.requires_confirmation("docker_action", {"action": "rm", "container": "c"})
    assert not tools.requires_confirmation("docker_action", {"action": "logs", "container": "c"})
    assert not tools.requires_confirmation("get_cpu", {})
    assert not tools.requires_confirmation("read_file", {"path": "/etc/hosts"})


def test_every_tool_is_classified():
    # Yeni eklenen bir araç sınıflandırmayı atlamasın: bilinen salt-okunur araçlar dışındakiler listede olmalı
    read_only = {"get_deprem", "web_search", "web_fetch", "system_summary", "speedtest", "updates",
                 "get_cpu", "get_memory", "get_disk", "get_processes", "get_services", "get_network",
                 "get_temperature", "get_logs", "list_files", "read_file", "firewall_native_status",
                 "firewall_native_list_rules", "playbook_list", "docker_list"}
    guarded = tools.ALWAYS_CONFIRM_TOOLS | set(tools.READ_ONLY_ACTIONS)
    assert set(tools.TOOLS) == read_only | guarded


class _FakeResp:
    status_code = 200

    def __init__(self, lines):
        self._lines = lines

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def aread(self):
        return b""


class _FakeStream:
    def __init__(self, resp):
        self.resp = resp

    async def __aenter__(self):
        return self.resp

    async def __aexit__(self, *exc):
        return False


def _fake_client(rounds):
    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        def stream(self, *a, **kw):
            return _FakeStream(_FakeResp([json.dumps(c) for c in rounds.pop(0)]))
    return FakeClient


def _run_chat(monkeypatch, *, confirm_enabled, answer):
    rounds = [
        [{"message": {"tool_calls": [{"function": {"name": "exec_command", "arguments": {"command": "rm -rf /tmp/x"}}}]}}],
        [{"message": {"content": "tamam"}}],
    ]
    monkeypatch.setattr(ollama.httpx, "AsyncClient", _fake_client(rounds))
    monkeypatch.setattr(ollama, "_confirmation_enabled", lambda: confirm_enabled)
    executed = []
    monkeypatch.setattr(ollama, "execute_tool", lambda n, a: executed.append((n, a)) or json.dumps({"ok": True}))
    auth_payload = {"sub": "admin", "role": "admin"}

    async def go():
        resp = await ollama.chat_stream({"messages": [{"role": "user", "content": "sil"}]}, _auth=auth_payload)
        events = []
        async for chunk in resp.body_iterator:
            line = chunk if isinstance(chunk, str) else chunk.decode()
            if not line.startswith("data: ") or "[DONE]" in line:
                continue
            ev = json.loads(line[6:])
            events.append(ev)
            if ev.get("type") == "confirm_required" and answer is not None:
                if answer == "other-user":
                    with pytest.raises(Exception):
                        await ollama.confirm_tool_call(ev["id"], {"approve": True}, _auth={"sub": "baska"})
                    await ollama.confirm_tool_call(ev["id"], {"approve": False}, _auth=auth_payload)
                else:
                    await ollama.confirm_tool_call(ev["id"], {"approve": answer}, _auth=auth_payload)
        return events

    return asyncio.run(go()), executed


def test_chat_runs_dangerous_tool_only_after_approval(monkeypatch):
    events, executed = _run_chat(monkeypatch, confirm_enabled=True, answer=True)
    types = [e.get("type") for e in events]
    assert "confirm_required" in types
    assert {"type": "confirm_result"}.items() <= next(e for e in events if e.get("type") == "confirm_result").items()
    assert executed == [("exec_command", {"command": "rm -rf /tmp/x"})]
    assert not ollama.PENDING_CONFIRMATIONS


def test_chat_skips_tool_when_rejected(monkeypatch):
    events, executed = _run_chat(monkeypatch, confirm_enabled=True, answer=False)
    assert executed == []
    result = next(e for e in events if e.get("type") == "tool_result")
    assert result["result"]["rejected"] is True
    assert not ollama.PENDING_CONFIRMATIONS


def test_only_chat_owner_can_confirm(monkeypatch):
    events, executed = _run_chat(monkeypatch, confirm_enabled=True, answer="other-user")
    assert executed == []


def test_chat_times_out_without_answer(monkeypatch):
    monkeypatch.setattr(ollama, "CONFIRM_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(ollama, "CONFIRM_KEEPALIVE_SECONDS", 0.02)
    events, executed = _run_chat(monkeypatch, confirm_enabled=True, answer=None)
    assert executed == []
    assert next(e for e in events if e.get("type") == "confirm_result")["approved"] is False


def test_confirmation_can_be_disabled(monkeypatch):
    events, executed = _run_chat(monkeypatch, confirm_enabled=False, answer=None)
    assert "confirm_required" not in [e.get("type") for e in events]
    assert executed == [("exec_command", {"command": "rm -rf /tmp/x"})]


def test_confirm_unknown_id_returns_404():
    r = client.post("/api/ollama/confirm/yok", headers=_h(), json={"approve": True})
    assert r.status_code == 404


def test_confirmation_default_is_on():
    from routers.settings import DEFAULT_CONFIG
    assert DEFAULT_CONFIG["ollama"]["require_confirmation"] is True


# --- asistanın settings aracı ----------------------------------------------

@pytest.fixture
def tool_config(tmp_path, monkeypatch):
    import pathlib
    cfg_path = pathlib.Path(tools.__file__).parent.parent / "config.json"
    saved = cfg_path.read_text() if cfg_path.exists() else None
    cfg_path.write_text(json.dumps({
        "_password_hash": "$2b$hash",
        "users": [{"username": "admin", "password_hash": "x", "totp_secret": "S"}],
        "paired_devices": [{"token": "t"}],
        "email": {"smtp_password": "gizli", "smtp_user": "ben"},
        "telegram": {"bot_token": "123:abc", "chat_id": "42"},
        "firms": {"api_key": "KEY"},
        "ollama": {"require_confirmation": True, "max_tool_rounds": 5},
    }))
    yield cfg_path
    if saved is None:
        cfg_path.unlink(missing_ok=True)
    else:
        cfg_path.write_text(saved)


def test_settings_tool_get_masks_secrets(tool_config):
    out = json.loads(tools.tool_settings({"action": "get"}))
    text = json.dumps(out)
    for secret in ("gizli", "123:abc", "KEY", "$2b$hash", "totp_secret"):
        assert secret not in text
    assert "users" not in out and "paired_devices" not in out
    assert out["email"]["smtp_password"] == "***" and out["email"]["smtp_user"] == "ben"
    assert out["telegram"]["chat_id"] == "42"


@pytest.mark.parametrize("values", [
    {"_password_hash": "x"},
    {"users": []},
    {"paired_devices": []},
    {"ollama": {"require_confirmation": False}},
    {"ollama": "kapali"},
])
def test_settings_tool_update_blocks_protected(tool_config, values):
    before = tool_config.read_text()
    out = json.loads(tools.tool_settings({"action": "update", "values": values}))
    assert "error" in out
    assert tool_config.read_text() == before


def test_settings_tool_update_allows_normal_keys(tool_config):
    out = json.loads(tools.tool_settings({"action": "update", "values": {"ollama": {"max_tool_rounds": 3}}}))
    assert out["success"] is True
    cfg = json.loads(tool_config.read_text())
    assert cfg["ollama"] == {"require_confirmation": True, "max_tool_rounds": 3}
