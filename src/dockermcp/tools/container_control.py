"""Container lifecycle, inspection, stats, and image pull/build/push.

These tools were documented but never reachable: the older modules under ``tools/containers``
each register on a private FastMCP instance. This module uses the shared server instance.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from typing import Annotated, Any, Literal

from docker.errors import APIError, BuildError, DockerException, ImageNotFound, NotFound
from pydantic import Field

from dockermcp import docker_context
from dockermcp.annotations import DESTRUCTIVE, READ_ONLY, WRITE
from dockermcp.mcp_instance import mcp

BUILD_LOG_LINES = 40


def _fail(message: str) -> dict[str, Any]:
    return {"success": False, "error": message}


async def _run(fn: Callable[[Any], dict[str, Any]]) -> dict[str, Any]:
    """Run blocking docker-py work off the event loop and turn its errors into a result."""
    if not docker_context.docker_available and not docker_context.initialize_docker_connection():
        return _fail(f"Docker is not available: {docker_context.docker_error}")
    try:
        return await asyncio.to_thread(fn, docker_context.docker_client)
    except (NotFound, ImageNotFound) as exc:
        return _fail(f"Not found: {exc.explanation or exc}")
    except APIError as exc:
        return _fail(f"Docker refused the request: {exc.explanation or exc}")
    except (DockerException, ValueError, OSError) as exc:
        return _fail(str(exc))


def _summary(container: Any) -> dict[str, Any]:
    return {"id": container.id[:12], "name": container.name, "state": container.status}


def _create(client: Any, options: dict[str, Any], start: bool) -> dict[str, Any]:
    container = client.containers.create(**options)
    if start:
        container.start()
        container.reload()
    verb = "Created and started" if start else "Created"
    return {
        "success": True,
        "operation": "create",
        "message": f"{verb} {container.name}",
        "container": _summary(container),
    }


@mcp.tool(annotations=DESTRUCTIVE)
async def manage_container(
    operation: Annotated[
        Literal["create", "start", "stop", "restart", "pause", "unpause", "remove"], "What to do with the container."
    ],
    container_id: Annotated[str | None, "Container ID or name (every operation except create)."] = None,
    image: Annotated[str | None, "Image for create, for example nginx:latest."] = None,
    name: Annotated[str | None, "Name for the new container (create)."] = None,
    command: Annotated[str | list[str] | None, "Command to run instead of the image default (create)."] = None,
    ports: Annotated[dict[str, int] | None, "Container port to host port, e.g. {'80/tcp': 8080} (create)."] = None,
    environment: Annotated[dict[str, str] | None, "Environment variables (create)."] = None,
    volumes: Annotated[list[str] | None, "Mounts as 'source:/path[:ro]' (create)."] = None,
    network: Annotated[str | None, "Network to join (create)."] = None,
    restart_policy: Annotated[
        Literal["no", "always", "unless-stopped", "on-failure"], "Restart policy (create)."
    ] = "no",
    start: Annotated[bool, "Start the container after create."] = True,
    timeout: Annotated[int, Field(description="Seconds to wait before a stop is forced.", ge=0, le=600)] = 10,
    force: Annotated[bool, "Remove even if the container is running (remove)."] = False,
    remove_volumes: Annotated[bool, "Also delete the container's anonymous volumes (remove)."] = False,
) -> dict[str, Any]:
    """Create, start, stop, restart, pause, unpause or remove a container.

    ## Return Format
    {"success": bool, "operation": str, "message": str, "container": {"id", "name", "state"}}
    or {"success": false, "error": str}

    ## Examples
    manage_container(operation="restart", container_id="web")
    manage_container(operation="create", image="nginx:latest", name="web", ports={"80/tcp": 8080})
    manage_container(operation="remove", container_id="web", force=True)
    """
    if operation == "create":
        if not image:
            return _fail("image is required to create a container")
        options: dict[str, Any] = {
            "image": image,
            "name": name,
            "command": command,
            "ports": ports,
            "environment": environment,
            "volumes": volumes,
            "network": network,
        }
        options = {key: value for key, value in options.items() if value is not None}
        if restart_policy != "no":
            options["restart_policy"] = {"Name": restart_policy}
        return await _run(lambda client: _create(client, options, start))

    if not container_id:
        return _fail(f"container_id is required to {operation} a container")

    def act(client: Any) -> dict[str, Any]:
        container = client.containers.get(container_id)
        if operation == "remove":
            info = {**_summary(container), "state": "removed"}
            container.remove(force=force, v=remove_volumes)
        else:
            if operation in ("stop", "restart"):
                getattr(container, operation)(timeout=timeout)
            else:
                getattr(container, operation)()
            container.reload()
            info = _summary(container)
        return {
            "success": True,
            "operation": operation,
            "message": f"{info['name']} is now {info['state']}",
            "container": info,
        }

    return await _run(act)


@mcp.tool(annotations=READ_ONLY)
async def inspect_container(
    container_id: Annotated[str, "Container ID or name."],
    show_environment: Annotated[bool, "Include environment values. They often contain passwords and keys."] = False,
) -> dict[str, Any]:
    """Show a container's configuration: image, state, ports, networks, mounts, labels, restart policy.

    Environment variables are listed by name only unless show_environment is true.

    ## Return Format
    {"success": bool, "container": {...}} or {"success": false, "error": str}

    ## Examples
    inspect_container(container_id="web")
    """
    from docker_mcp.web_queries import inspect_container_sync

    def look(_client: Any) -> dict[str, Any]:
        info = inspect_container_sync(container_id)["container"]
        if not show_environment:
            info["environment"] = sorted(info["environment"])
        return {"success": True, "container": info}

    return await _run(look)


def _stats_row(container: Any) -> dict[str, Any]:
    raw = container.stats(stream=False)
    cpu, before = raw.get("cpu_stats") or {}, raw.get("precpu_stats") or {}
    used = (cpu.get("cpu_usage") or {}).get("total_usage", 0) - (before.get("cpu_usage") or {}).get("total_usage", 0)
    system = cpu.get("system_cpu_usage", 0) - before.get("system_cpu_usage", 0)
    memory = raw.get("memory_stats") or {}
    # Same as "docker stats": the page cache is not counted as used memory.
    memory_used = memory.get("usage", 0) - (memory.get("stats") or {}).get("inactive_file", 0)
    limit = memory.get("limit", 0)
    networks = (raw.get("networks") or {}).values()
    blocks = (raw.get("blkio_stats") or {}).get("io_service_bytes_recursive") or []
    return {
        "cpu_percent": round(used / system * cpu.get("online_cpus", 1) * 100, 2) if system > 0 else 0.0,
        "memory_used_bytes": memory_used,
        "memory_limit_bytes": limit,
        "memory_percent": round(memory_used / limit * 100, 2) if limit else 0.0,
        "network_received_bytes": sum(net.get("rx_bytes", 0) for net in networks),
        "network_sent_bytes": sum(net.get("tx_bytes", 0) for net in networks),
        "block_read_bytes": sum(b["value"] for b in blocks if b.get("op", "").lower() == "read"),
        "block_written_bytes": sum(b["value"] for b in blocks if b.get("op", "").lower() == "write"),
        "processes": (raw.get("pids_stats") or {}).get("current", 0),
    }


@mcp.tool(annotations=READ_ONLY)
async def get_container_stats(container_id: Annotated[str, "Container ID or name."]) -> dict[str, Any]:
    """Measure a running container's CPU, memory, network and disk use once (takes about 2 seconds).

    ## Return Format
    {"success": bool, "container": {...}, "stats": {"cpu_percent", "memory_used_bytes", ...}}

    ## Examples
    get_container_stats(container_id="web")
    """

    def measure(client: Any) -> dict[str, Any]:
        container = client.containers.get(container_id)
        if container.status != "running":
            return _fail(f"{container.name} is {container.status}, so there is nothing to measure")
        return {"success": True, "container": _summary(container), "stats": _stats_row(container)}

    return await _run(measure)


@mcp.tool(annotations=READ_ONLY)
async def get_container_resources(container_id: Annotated[str, "Container ID or name."]) -> dict[str, Any]:
    """Show the CPU, memory and process limits set on a container. null means no limit.

    ## Return Format
    {"success": bool, "container": {...}, "limits": {"memory_bytes", "cpus", "cpu_shares", ...}}

    ## Examples
    get_container_resources(container_id="web")
    """

    def look(client: Any) -> dict[str, Any]:
        container = client.containers.get(container_id)
        host = container.attrs.get("HostConfig") or {}
        nano = host.get("NanoCpus") or 0
        pids = host.get("PidsLimit") or 0
        return {
            "success": True,
            "container": _summary(container),
            "limits": {
                "memory_bytes": host.get("Memory") or None,
                "memory_reservation_bytes": host.get("MemoryReservation") or None,
                "cpus": nano / 1e9 if nano else None,
                "cpu_shares": host.get("CpuShares") or None,
                "cpuset": host.get("CpusetCpus") or None,
                "pids": pids if pids > 0 else None,
                "shm_bytes": host.get("ShmSize") or None,
            },
        }

    return await _run(look)


@mcp.tool(annotations=WRITE)
async def pull_image(
    repository: Annotated[str, "Image name, for example nginx or ghcr.io/owner/app."],
    tag: Annotated[str, "Tag to pull."] = "latest",
) -> dict[str, Any]:
    """Pull an image from its registry and say whether the local copy changed.

    ## Return Format
    {"success": bool, "message": str, "image_id": str, ...} or {"success": false, "error": str}

    ## Examples
    pull_image(repository="nginx", tag="1.27")
    """
    from docker_mcp.web_queries import pull_image_sync

    def pull(_client: Any) -> dict[str, Any]:
        return {"success": True, **pull_image_sync(repository, tag)}

    return await _run(pull)


@mcp.tool(annotations=WRITE)
async def build_image(
    path: Annotated[str, "Folder that contains the Dockerfile."],
    tag: Annotated[str, "Name for the result, for example myapp:dev."],
    dockerfile: Annotated[str, "Dockerfile name inside the folder."] = "Dockerfile",
    build_args: Annotated[dict[str, str] | None, "Build arguments."] = None,
    target: Annotated[str | None, "Build stage to stop at."] = None,
    no_cache: Annotated[bool, "Ignore the build cache."] = False,
    pull: Annotated[bool, "Look for a newer base image first."] = False,
) -> dict[str, Any]:
    """Build an image from a Dockerfile. Returns when the build has finished.

    ## Return Format
    {"success": bool, "message": str, "image_id": str, "log": [last lines]}

    ## Examples
    build_image(path="C:/projects/myapp", tag="myapp:dev")
    """
    if not os.path.isfile(os.path.join(path, dockerfile)):
        return _fail(f"No {dockerfile} in {path}")

    def build(client: Any) -> dict[str, Any]:
        try:
            image, log = client.images.build(
                path=path,
                tag=tag,
                dockerfile=dockerfile,
                buildargs=build_args,
                target=target,
                nocache=no_cache,
                pull=pull,
                rm=True,
            )
        except BuildError as exc:
            lines = [entry["stream"].rstrip() for entry in exc.build_log if entry.get("stream", "").strip()]
            return {**_fail(f"Build failed: {exc.msg}"), "log": lines[-BUILD_LOG_LINES:]}
        lines = [entry["stream"].rstrip() for entry in log if entry.get("stream", "").strip()]
        return {
            "success": True,
            "message": f"Built {tag}",
            "image_id": image.id,
            "size_bytes": image.attrs.get("Size", 0),
            "log": lines[-BUILD_LOG_LINES:],
        }

    return await _run(build)


@mcp.tool(annotations=DESTRUCTIVE)
async def push_image(
    repository: Annotated[str, "Image name including the registry or account, for example owner/app."],
    tag: Annotated[str, "Tag to push."] = "latest",
) -> dict[str, Any]:
    """Upload a local image to its registry. This publishes it and replaces the tag there.

    Uses the login that Docker already has (docker login).

    ## Return Format
    {"success": bool, "message": str, "digest": str | null} or {"success": false, "error": str}

    ## Examples
    push_image(repository="owner/app", tag="1.0.0")
    """

    def push(client: Any) -> dict[str, Any]:
        client.images.get(f"{repository}:{tag}")
        digest = None
        for event in client.images.push(repository, tag=tag, stream=True, decode=True):
            if event.get("error"):
                return _fail(f"Push failed: {event['error']}")
            digest = (event.get("aux") or {}).get("Digest", digest)
        return {"success": True, "message": f"Pushed {repository}:{tag}", "digest": digest}

    return await _run(push)
