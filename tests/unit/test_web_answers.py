"""Regression tests for what the dashboard gets from the backend. Docker and the LLM are faked."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials
from fastapi.testclient import TestClient

from docker_mcp import web, web_queries
from docker_mcp.auth import authenticate
from dockermcp import docker_context
from dockermcp.tools.compose import compose_management
from server import web_app


@pytest.mark.parametrize("page", ["containers", "images", "volumes", "networks", "system", "disk", "junk"])
def test_every_page_says_in_plain_words_that_docker_is_off(monkeypatch, page):
    def refuse():
        raise web_queries.DockerUnavailable("HTTPConnectionPool(host='127.0.0.1', port=9): Max retries exceeded")

    monkeypatch.setattr(web_queries, "require_client", refuse)
    answer = TestClient(web_app).get(f"/api/{page}")
    assert answer.status_code == 503
    assert answer.json()["detail"] == web.DOCKER_NOT_RUNNING


def test_compose_says_in_plain_words_that_docker_is_off(monkeypatch):
    monkeypatch.setattr(docker_context, "docker_available", False)
    monkeypatch.setattr(compose_management, "docker_available", False)
    answer = TestClient(web_app).get("/api/compose/projects").json()
    assert answer == {"success": False, "error": web.DOCKER_NOT_RUNNING}


def test_chat_needs_no_login_by_default(monkeypatch):
    monkeypatch.delenv("MCP_USER", raising=False)
    monkeypatch.delenv("MCP_PASS", raising=False)
    assert authenticate(None) == ""


@pytest.mark.parametrize(
    ("user", "password", "sent"),
    [
        ("ann", "pw", None),
        ("ann", "pw", ("ann", "wrong")),
        ("ann", "pw", ("sandra", "sandra123")),
        ("ann", "", ("ann", "")),
    ],
)
def test_configured_login_is_enforced(monkeypatch, user, password, sent):
    monkeypatch.setenv("MCP_USER", user)
    monkeypatch.setenv("MCP_PASS", password)
    credentials = HTTPBasicCredentials(username=sent[0], password=sent[1]) if sent else None
    with pytest.raises(HTTPException) as error:
        authenticate(credentials)
    assert error.value.status_code == 401


def test_configured_login_is_accepted(monkeypatch):
    monkeypatch.setenv("MCP_USER", "ann")
    monkeypatch.setenv("MCP_PASS", "pw")
    assert authenticate(HTTPBasicCredentials(username="ann", password="pw")) == "ann"


def _chat(monkeypatch, reply):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        web.httpx, "AsyncClient", lambda **k: real_client(transport=httpx.MockTransport(lambda _r: reply), **k)
    )

    async def collect():
        return [event async for event in web._chat_stream("hi", "ollama", "m", "http://llm.test", "", [], False)]

    events = asyncio.run(collect())
    assert all(event.startswith("data: ") and event.endswith("\n\n") for event in events)
    return [json.loads(event[6:]) for event in events]


def test_plain_chat_streams_events_the_page_understands(monkeypatch):
    lines = "\n".join(json.dumps({"message": {"content": part}}) for part in ("Hel", "lo"))
    events = _chat(monkeypatch, httpx.Response(200, text=lines))
    assert "".join(e["content"] for e in events if e["type"] == "text") == "Hello"
    assert events[-1]["type"] == "done"


def test_chat_shows_why_the_llm_did_not_answer(monkeypatch):
    events = _chat(monkeypatch, httpx.Response(404, json={"error": "model 'm' not found"}))
    assert "model 'm' not found" in events[0]["content"]


def test_volumes_say_who_uses_them(monkeypatch):
    mount = {"Type": "volume", "Name": "db"}
    client = MagicMock()
    client.volumes.list.return_value = [SimpleNamespace(name=n, attrs={"Name": n}) for n in ("db", "old")]
    client.containers.list.return_value = [
        SimpleNamespace(attrs={"Mounts": [mount, {"Type": "bind", "Source": "/x"}]}),
        SimpleNamespace(attrs={"Mounts": [mount]}),
    ]
    monkeypatch.setattr(web_queries, "require_client", lambda: client)
    rows = web_queries.list_volumes_sync()["volumes"]
    assert {row["name"]: row["ref_count"] for row in rows} == {"db": 2, "old": 0}


def test_compose_scan_finds_files_and_skips_hidden_folders(tmp_path):
    for folder in ("shop", ".git", "node_modules"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "docker-compose.yml").write_text("services:\n  web:\n    image: x\n")
    found = web_queries.scan_compose_files_sync(str(tmp_path))
    assert [(f["repo"], f["services"]) for f in found["files"]] == [("shop", 1)]
