"""What the installed app and the Claude Desktop bundle depend on. No Docker needed."""

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

import dockermcp
from docker_mcp import examples_api
from dockermcp import fleet_surface

REPO = Path(__file__).resolve().parents[2]


def test_every_version_is_the_same():
    found = {
        name: json.loads((REPO / name).read_text(encoding="utf-8"))["version"]
        for name in ("manifest.json", "mcpb/manifest.json", "native/tauri.conf.json", "server.json")
    }
    assert set(found.values()) == {dockermcp.__version__}, found


def test_examples_run_through_the_frozen_backend_not_as_a_script(monkeypatch):
    script = REPO / "examples" / "basic_usage.py"
    assert examples_api._python_command(script) == [sys.executable, "-u", str(script)]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert examples_api._python_command(script) == [sys.executable, "--run-example", "basic_usage.py"]


def test_skill_resource_is_the_real_file():
    assert "manage_container" in fleet_surface.SKILLS_MD


def test_request_log_counts_requests_but_not_itself():
    from fastapi import FastAPI

    from docker_mcp.request_log import LOG_PATH, RequestLog, RequestLogMiddleware

    app, log = FastAPI(), RequestLog()
    app.add_middleware(RequestLogMiddleware, log=log)
    app.add_api_route(LOG_PATH, log.snapshot, methods=["GET"])
    client = TestClient(app)
    client.get("/missing", headers={"origin": "http://tauri.localhost"})
    body = client.get(LOG_PATH).json()
    assert body["count"] == 1
    assert body["requests"][0]["status"] == 404
    assert body["requests"][0]["origin"] == "http://tauri.localhost"
