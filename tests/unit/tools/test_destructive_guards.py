"""Tools that can destroy data must refuse, preview, or be marked. Nothing here reaches a real Docker."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from dockermcp import docker_context
from dockermcp.mcp_instance import get_mcp
from dockermcp.tools import agentic_workflows
from dockermcp.tools.compose import compose_management
from dockermcp.tools.desktop import desktop_recovery, desktop_update
from dockermcp.tools.images import image_management
from dockermcp.tools.networks import network_management
from dockermcp.tools.system import system_management
from dockermcp.tools.volumes import volume_management


@pytest.fixture
def no_wipe(monkeypatch, tmp_path):
    """Replace every step of the update tool, and point its data folders at a temporary folder."""
    data = tmp_path / "Docker"
    data.mkdir()
    (data / "disk.vhdx").write_text("containers")
    steps = {}
    for name in ("_stop_docker_desktop", "_clear_update_temp", "_restart_docker_desktop", "_verify_daemon_startup"):
        steps[name] = AsyncMock(return_value={"success": True, "responsive": True, "attempts": 1, "path": "x"})
        monkeypatch.setattr(desktop_update, name, steps[name])
    monkeypatch.setattr(desktop_update, "_docker_data_paths", lambda: [data])
    monkeypatch.setattr(desktop_update.asyncio, "sleep", AsyncMock())
    return SimpleNamespace(data=data, steps=steps)


@pytest.mark.parametrize("phrase", ["", "yes", "true", "DELETE ALL DOCKER DATA"])
def test_full_wipe_is_refused_without_the_phrase(no_wipe, phrase):
    result = asyncio.run(desktop_update.docker_desktop_update(full_wipe=True, confirm_data_loss=phrase))
    assert result["status"] == "error"
    assert "ALL containers, images and volumes" in result["message"]
    assert (no_wipe.data / "disk.vhdx").exists()
    for step in no_wipe.steps.values():
        step.assert_not_called()


def test_full_wipe_runs_with_the_phrase(no_wipe):
    result = asyncio.run(
        desktop_update.docker_desktop_update(full_wipe=True, confirm_data_loss=desktop_update.WIPE_PHRASE)
    )
    assert result["status"] == "success"
    assert not no_wipe.data.exists()


def test_normal_update_keeps_the_data(no_wipe):
    result = asyncio.run(desktop_update.docker_desktop_update())
    assert result["status"] == "success"
    assert (no_wipe.data / "disk.vhdx").exists()


def test_nothing_recommends_a_wipe():
    from pathlib import Path

    folder = Path(desktop_update.__file__).parent
    for name in ("desktop_status.py", "desktop_recovery.py"):
        text = (folder / name).read_text(encoding="utf-8")
        assert "full_wipe" not in text and "FullWipe" not in text


def _volume(name, refs, size=10, anonymous=False):
    labels = {"com.docker.volume.anonymous": ""} if anonymous else None
    return {"Name": name, "Labels": labels, "UsageData": {"RefCount": refs, "Size": size}}


@pytest.fixture
def volumes(monkeypatch):
    client = MagicMock()
    client.volumes.list.return_value = [SimpleNamespace(name=n) for n in ("old-db", "anon")]
    client.df.return_value = {
        "Volumes": [_volume("used-db", 1), _volume("old-db", 0, 100), _volume("anon", 0, 7, anonymous=True)]
    }
    monkeypatch.setattr(volume_management, "docker_client", client)
    monkeypatch.setattr("dockermcp.docker_context.docker_available", True)
    return client


@pytest.mark.parametrize(
    ("filters", "expected", "size"), [({}, ["anon"], 7), ({"all": "true"}, ["old-db", "anon"], 107)]
)
def test_volume_dry_run_shows_what_docker_would_delete(volumes, filters, expected, size):
    result = asyncio.run(volume_management.prune_volumes(filters=filters, dry_run=True))
    assert result["volumes_that_would_be_deleted"] == expected
    assert result["space_that_would_be_reclaimed"] == size
    volumes.volumes.prune.assert_not_called()


def test_volume_dry_run_refuses_a_filter_it_cannot_preview(volumes):
    result = asyncio.run(volume_management.prune_volumes(filters={"until": "1h"}, dry_run=True))
    assert result["status"] == "error"
    volumes.volumes.prune.assert_not_called()


@pytest.fixture
def images(monkeypatch):
    client = MagicMock()
    used = SimpleNamespace(id="used", attrs={"Size": 5})
    unused = SimpleNamespace(id="unused", attrs={"Size": 6})
    dangling = SimpleNamespace(id="dangling", attrs={"Size": 7})
    client.images.list.side_effect = lambda filters=None: [dangling] if filters else [used, unused, dangling]
    client.containers.list.return_value = [SimpleNamespace(attrs={"ImageID": "used"})]
    client.images.prune.return_value = {"ImagesDeleted": None, "SpaceReclaimed": 0}
    monkeypatch.setattr(image_management, "docker_client", client)
    monkeypatch.setattr("dockermcp.docker_context.docker_available", True)
    return client


@pytest.mark.parametrize(("filters", "expected"), [({}, ["dangling"]), ({"dangling": False}, ["unused", "dangling"])])
def test_image_dry_run_shows_what_docker_would_delete(images, filters, expected):
    result = asyncio.run(image_management.prune_images(filters=filters, dry_run=True))
    assert result["images_that_would_be_deleted"] == expected
    images.images.prune.assert_not_called()


def test_image_prune_with_nothing_to_delete(images):
    result = asyncio.run(image_management.prune_images(filters={}, dry_run=False))
    assert result["status"] == "success"
    assert result["count"] == 0


@pytest.mark.parametrize(("host", "tried"), [("tcp://10.0.0.9:2376", 1), ("", 3)])
def test_a_chosen_engine_is_never_replaced_by_the_local_one(monkeypatch, host, tried):
    attempts = []

    def refuse(**kwargs):
        attempts.append(kwargs)
        raise docker_context.docker.errors.DockerException("unreachable")

    for name in ("docker_client", "docker_available", "docker_error"):
        monkeypatch.setattr(docker_context, name, getattr(docker_context, name))
    monkeypatch.setattr(docker_context, "_sync_dependent_modules", lambda: None)
    monkeypatch.setattr(docker_context.sys, "platform", "win32")
    monkeypatch.setattr(docker_context.docker, "from_env", refuse)
    monkeypatch.setattr(docker_context.docker, "DockerClient", refuse)
    monkeypatch.setenv("DOCKER_HOST", host)
    assert docker_context.initialize_docker_connection() is False
    assert len(attempts) == tried


@pytest.fixture
def system(monkeypatch):
    client = MagicMock()
    for kind in (client.containers, client.images, client.networks, client.volumes):
        kind.prune.return_value = {"SpaceReclaimed": 1}
    client.api.prune_builds.return_value = {"SpaceReclaimed": 1}
    monkeypatch.setattr(system_management, "docker_client", client)
    monkeypatch.setattr("dockermcp.docker_context.docker_available", True)
    return client


def test_system_prune_leaves_volumes_and_tagged_images(system):
    result = asyncio.run(system_management.prune_system(system_management.PruneSystemRequest()))
    assert result.status == "success"
    system.volumes.prune.assert_not_called()
    system.images.prune.assert_called_once_with(filters={"dangling": True})


def test_system_prune_says_what_failed(system):
    system.networks.prune.side_effect = RuntimeError("engine is busy")
    result = asyncio.run(system_management.prune_system(system_management.PruneSystemRequest()))
    assert result.status == "error"
    assert result.error == "Could not prune networks: engine is busy"
    assert result.pruned_data["total_space_reclaimed"] == 3


@pytest.mark.parametrize(("code", "killed", "failed"), [(0, 3, 0), (128, 0, 0), (5, 0, 3)])
def test_recover_reports_only_what_it_ended(monkeypatch, code, killed, failed):
    run = AsyncMock(return_value=SimpleNamespace(wait=AsyncMock(return_value=code)))
    monkeypatch.setattr(desktop_recovery.asyncio, "create_subprocess_exec", run)
    monkeypatch.setattr(desktop_recovery.asyncio, "sleep", AsyncMock())
    monkeypatch.setattr(desktop_recovery, "_restart_docker_desktop", AsyncMock(return_value={"success": True}))
    monkeypatch.setattr(
        desktop_recovery,
        "_verify_daemon_responsiveness",
        AsyncMock(return_value={"responsive": True, "attempts": 1}),
    )
    result = asyncio.run(desktop_recovery.docker_daemon_recover())
    stage = result["data"]["stages"]["kill_processes"]
    assert (len(stage["killed"]), len(stage["failed"])) == (killed, failed)
    assert result["status"] == "success"
    assert ("still runs" in result["message"]) is bool(failed)


@pytest.mark.parametrize("remove_volumes", [False, True])
def test_rollback_keeps_volumes_unless_asked(monkeypatch, remove_volumes):
    down = AsyncMock(return_value={"success": True})
    monkeypatch.setattr(agentic_workflows, "_compose_down", down)
    extra = {"remove_volumes": True} if remove_volumes else {}
    result = asyncio.run(agentic_workflows.agentic_workflow(operation="rollback", project="shop", **extra))
    assert result["success"]
    down.assert_awaited_once_with(project="shop", volumes=remove_volumes)


def test_forced_network_removal_disconnects_first(monkeypatch):
    network = MagicMock(attrs={"Containers": {"abc": {}}})
    client = MagicMock()
    client.networks.get.return_value = network
    monkeypatch.setattr(network_management, "docker_client", client)
    monkeypatch.setattr("dockermcp.docker_context.docker_available", True)
    asyncio.run(network_management.remove_network("net", force=True))
    network.disconnect.assert_called_once_with("abc", force=True)
    network.remove.assert_called_once_with()


def test_compose_output_as_array_and_as_lines():
    assert compose_management._parse_json_rows('[{"Name":"a"},{"Name":"b"}]') == [{"Name": "a"}, {"Name": "b"}]
    assert compose_management._parse_json_rows('{"Name":"a"}\n{"Name":"b"}') == [{"Name": "a"}, {"Name": "b"}]
    assert compose_management._parse_json_rows("") == []


def test_every_tool_says_whether_it_is_dangerous():
    tools = {tool.name: tool.annotations for tool in asyncio.run(get_mcp().list_tools())}
    documented = {
        "compose_operations",
        "manage_container",
        "inspect_container",
        "get_container_stats",
        "get_container_resources",
        "pull_image",
        "build_image",
        "push_image",
    }
    assert documented <= set(tools)
    assert [name for name, hints in tools.items() if hints is None or hints.destructiveHint is None] == []
    for name, hints in tools.items():
        if name.startswith(("remove_", "prune_", "docker_daemon_", "docker_desktop_update")):
            assert hints.destructiveHint is True, name
