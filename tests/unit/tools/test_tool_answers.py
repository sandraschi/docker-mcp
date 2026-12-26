"""Regression tests for tools that failed or answered wrongly against a real Docker. All calls are faked."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from docker_mcp import sampling
from docker_mcp.config import SamplingConfig
from dockermcp.prefabs import build_desktop_status_card
from dockermcp.tools.containers import container_exec
from dockermcp.tools.desktop import desktop_recovery
from dockermcp.tools.gpu import gpu_management
from dockermcp.tools.images import image_management
from dockermcp.tools.system.system_management import parse_duration_string


@pytest.fixture(autouse=True)
def docker_is_up(monkeypatch):
    monkeypatch.setattr("dockermcp.docker_context.docker_available", True)


def _image(layers, env):
    attrs = {"RootFS": {"Layers": layers}, "Config": {"Env": env}}
    return SimpleNamespace(id="x", tags=["x"], attrs=attrs)


def test_image_compare_with_digest_layers_and_no_env(monkeypatch):
    client = MagicMock()
    client.images.get.side_effect = [_image(["sha256:a"], None), _image(["sha256:a", "sha256:b"], ["A=1"])]
    monkeypatch.setattr(image_management, "docker_client", client)
    result = asyncio.run(image_management.image_compare("one", "two"))
    assert result["success"] is True


def test_image_search_filters_locally(monkeypatch):
    client = MagicMock()
    client.images.search.return_value = [
        {"name": "nginx", "is_official": True, "star_count": 9},
        {"name": "other", "is_official": False, "star_count": 1},
    ]
    monkeypatch.setattr(image_management, "docker_client", client)
    result = asyncio.run(image_management.search_images("nginx", limit=5, filters={"is-official": "true"}))
    assert [item["name"] for item in result["results"]] == ["nginx"]
    client.images.search.assert_called_once_with("nginx", limit=5)


@pytest.mark.parametrize(("text", "seconds"), [("30s", 30), ("1h30m", 5400), ("2D", 172800)])
def test_durations(text, seconds):
    assert parse_duration_string(text) == seconds


@pytest.mark.parametrize("text", ["", "h", "10", "1h x"])
def test_bad_durations(text):
    with pytest.raises(ValueError):
        parse_duration_string(text)


def test_gpu_list_reads_nvidia_smi_csv(monkeypatch):
    row = (
        "0, NVIDIA GeForce RTX 4090, 24564 MiB, 4300 MiB, 19800 MiB, 3 %, 1 %, 40, 30.5 W, 450.00 W, 610.1, 0:1, GPU-1"
    )
    run = MagicMock(return_value=SimpleNamespace(stdout=row + "\n"))
    monkeypatch.setattr(gpu_management.subprocess, "run", run)
    fake = SimpleNamespace(_nvidia_smi_available=True, _nvidia_smi_bin="nvidia-smi")
    gpus = gpu_management.GPUManager._get_gpu_info_nvidia_smi(fake)
    assert gpus[0]["name"] == "NVIDIA GeForce RTX 4090"
    assert gpus[0]["uuid"] == "GPU-1"
    assert "--format=csv,noheader" in run.call_args.args[0]


def _container(exit_code, result):
    container = MagicMock()
    container.client.api.exec_create.return_value = {"Id": "e"}
    container.client.api.exec_start.return_value = result
    container.client.api.exec_inspect.return_value = {"ExitCode": exit_code}
    return container


def test_failed_command_still_returns_its_output(monkeypatch):
    client = MagicMock()
    client.containers.get.return_value = _container(3, (b"half done", b"boom"))
    monkeypatch.setattr("docker.from_env", lambda *a, **k: client)
    monkeypatch.setattr(container_exec, "docker_client", client, raising=False)
    answer = asyncio.run(container_exec.execute_in_container(container_id="c", command="run 'a b'"))
    assert (answer.status, answer.exit_code) == ("error", 3)
    assert "half done" in answer.output and "boom" in answer.output
    sent = client.containers.get.return_value.client.api.exec_create.call_args
    assert ["run", "a b"] in (*sent.args, *sent.kwargs.values())


@pytest.mark.parametrize(("healthy", "word"), [(True, "Healthy"), (False, "Check daemon")])
def test_status_card_tells_the_truth(healthy, word):
    data = {"daemon_healthy": healthy, "checks": {"container_summary": {"running": 12, "stopped": 3}}}
    text = json.dumps(build_desktop_status_card({"status": "success", "data": data}).to_json(), default=str)
    assert word in text
    assert "Docker Desktop Status" in text
    assert '"12"' in text


def test_status_card_without_data_does_not_claim_health():
    card = build_desktop_status_card({"status": "error"})
    assert "Healthy" not in json.dumps(card.to_json(), default=str)


def test_daemon_restart_uses_docker_desktop_restart(monkeypatch):
    process = MagicMock(returncode=1)
    process.communicate = AsyncMock(return_value=(b"", b"no such command"))
    start = AsyncMock(return_value=process)
    monkeypatch.setattr(desktop_recovery.asyncio, "create_subprocess_exec", start)
    result = asyncio.run(desktop_recovery.docker_daemon_restart())
    assert start.call_args.args[:3] == ("docker", "desktop", "restart")
    assert "no such command" in str(result)


def _sample(monkeypatch, reply):
    seen = {}

    def answer(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return reply

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        sampling.httpx, "AsyncClient", lambda **k: real_client(transport=httpx.MockTransport(answer), **k)
    )
    handler = sampling.DockerSamplingHandler(SamplingConfig("http://llm.test/v1", "tiny", None))
    message = SimpleNamespace(role="user", content=SimpleNamespace(text="hello"))
    return seen, handler([message], SimpleNamespace(systemPrompt="be brief"), None)


def test_sampling_calls_the_v1_address(monkeypatch):
    seen, call = _sample(monkeypatch, httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]}))
    assert asyncio.run(call) == "hi"
    assert seen["url"] == "http://llm.test/v1/chat/completions"
    assert [m["role"] for m in seen["body"]["messages"]] == ["system", "user"]


def test_sampling_names_a_missing_model(monkeypatch):
    _seen, call = _sample(monkeypatch, httpx.Response(404))
    with pytest.raises(RuntimeError, match="tiny"):
        asyncio.run(call)
