"""Agentic Docker workflows - compose deploy, cleanup, diagnose, and rollback."""

from __future__ import annotations

import asyncio
from typing import Annotated, Any

from dockermcp.annotations import DESTRUCTIVE
from dockermcp.docker_context import docker_client
from dockermcp.mcp_instance import mcp
from dockermcp.tools.compose.compose_management import _compose_down, _compose_logs, _compose_ps, _compose_up


def _health_check(containers: list[dict[str, Any]]) -> dict[str, Any]:
    healthy = []
    unhealthy = []
    for c in containers:
        status = (c.get("Status") or "").lower()
        state = (c.get("State") or "").lower()
        name = c.get("Name") or c.get("name") or "?"
        if state == "running" and "unhealthy" not in status:
            healthy.append(name)
        else:
            unhealthy.append(
                {"name": name, "reason": f"state={state}" if state != "running" else "health check failing"}
            )
    return {"healthy": healthy, "unhealthy": unhealthy, "total": len(containers), "healthy_count": len(healthy)}


@mcp.tool(annotations=DESTRUCTIVE)
async def agentic_workflow(
    operation: Annotated[str, "Workflow: deploy_compose, cleanup, diagnose, rollback."],
    project: Annotated[str | None, "Compose project name (required for deploy/rollback/diagnose)."] = None,
    build: Annotated[bool, "Rebuild images before deploy."] = False,
    project_dir: Annotated[
        str | None, "Folder with the compose file (deploy). Needed for a project that Docker does not know yet."
    ] = None,
    remove_volumes: Annotated[bool, "Rollback only: also delete the project's volumes and all data in them."] = False,
    resource_type: Annotated[str, "Resource type for cleanup: images, volumes, networks, all."] = "all",
) -> dict[str, Any]:
    """Multi-step Docker agentic workflows.

    ## Operations
    - **deploy_compose**: Start a compose project, wait, health-check, suggest rollback on failure.
    - **cleanup**: Prune unused Docker resources in dependency order (images, volumes, networks).
    - **diagnose**: Collect container states, logs, and system resources for a compose project.
    - **rollback**: Stop a compose project and remove its containers. Volumes (databases, uploads)
      are kept unless remove_volumes is true.

    ## Return Format
    {"success": bool, "operation": str, "summary": str, "steps": [...], "data": {...}}

    ## Examples
    agentic_workflow(operation="deploy_compose", project="myapp", build=True)
    agentic_workflow(operation="cleanup", resource_type="all")
    agentic_workflow(operation="diagnose", project="myapp")
    agentic_workflow(operation="rollback", project="myapp")
    """
    steps = []

    if operation == "deploy_compose":
        if not project:
            return {
                "success": False,
                "operation": operation,
                "summary": "Missing project name",
                "steps": [],
                "data": {},
            }
        steps.append({"name": "deploy", "status": "running", "detail": ""})
        deploy_result = await _compose_up(project=project, build=build, project_dir=project_dir)
        steps[-1] = {
            "name": "deploy",
            "status": "ok" if deploy_result.get("success") else "fail",
            "detail": deploy_result.get("message", deploy_result.get("error", "")),
        }
        if not deploy_result.get("success"):
            return {
                "success": False,
                "operation": operation,
                "summary": f"Deploy failed: {deploy_result.get('error')}",
                "steps": steps,
                "data": {},
            }
        steps.append({"name": "health_check", "status": "pending", "detail": ""})
        await asyncio.sleep(3)
        listing = await _compose_ps(project)
        health = _health_check(listing.get("containers", []))
        steps[-1] = {
            "name": "health_check",
            "status": "ok" if health["healthy_count"] == health["total"] else "degraded",
            "detail": f"{health['healthy_count']}/{health['total']} healthy",
        }
        suggestion = ""
        if health["unhealthy"]:
            suggestion = f"Rollback recommended: {len(health['unhealthy'])} unhealthy services"
        return {
            "success": health["healthy_count"] > 0,
            "operation": operation,
            "summary": f"Deployed {project}: {health['healthy_count']}/{health['total']} services healthy",
            "steps": steps,
            "data": {"project": project, "health": health, "suggestion": suggestion},
        }

    elif operation == "cleanup":
        results = {}
        if resource_type in ("images", "all"):
            steps.append({"name": "prune_images", "status": "running", "detail": ""})
            try:
                client = docker_client
                img_result = client.images.prune(filters={"dangling": True})
                reclaimed = img_result.get("SpaceReclaimed", 0)
                count = len(img_result.get("ImagesDeleted") or [])
                steps[-1] = {
                    "name": "prune_images",
                    "status": "ok",
                    "detail": f"Removed {count} images ({reclaimed / 1024 / 1024:.1f} MB)",
                }
                results["images"] = {"count": count, "reclaimed_bytes": reclaimed}
            except Exception as e:
                steps[-1] = {"name": "prune_images", "status": "fail", "detail": str(e)}
        if resource_type in ("volumes", "all"):
            steps.append({"name": "prune_volumes", "status": "running", "detail": ""})
            try:
                client = docker_client
                vol_result = client.volumes.prune()
                count = len(vol_result.get("VolumesDeleted") or [])
                steps[-1] = {"name": "prune_volumes", "status": "ok", "detail": f"Removed {count} volumes"}
                results["volumes"] = {"count": count}
            except Exception as e:
                steps[-1] = {"name": "prune_volumes", "status": "fail", "detail": str(e)}
        if resource_type in ("networks", "all"):
            steps.append({"name": "prune_networks", "status": "running", "detail": ""})
            try:
                client = docker_client
                net_result = client.networks.prune()
                count = len(net_result.get("NetworksDeleted") or [])
                steps[-1] = {"name": "prune_networks", "status": "ok", "detail": f"Removed {count} networks"}
                results["networks"] = {"count": count}
            except Exception as e:
                steps[-1] = {"name": "prune_networks", "status": "fail", "detail": str(e)}
        failed = [step["name"] for step in steps if step["status"] == "fail"]
        if not steps:
            failed = [f"unknown resource_type {resource_type}"]
        return {
            "success": not failed,
            "operation": operation,
            "summary": f"Cleanup failed: {', '.join(failed)}" if failed else "Cleanup completed",
            "steps": steps,
            "data": results,
        }

    elif operation == "diagnose":
        if not project:
            return {
                "success": False,
                "operation": operation,
                "summary": "Missing project name",
                "steps": [],
                "data": {},
            }
        steps.append({"name": "list_containers", "status": "running", "detail": ""})
        listing = await _compose_ps(project)
        containers = listing.get("containers", [])
        if not containers:
            detail = listing.get("error") or f"No containers found for project {project}"
            steps[-1] = {"name": "list_containers", "status": "fail", "detail": detail}
            return {"success": False, "operation": operation, "summary": detail, "steps": steps, "data": {}}
        steps[-1] = {"name": "list_containers", "status": "ok", "detail": f"Found {len(containers)} containers"}
        steps.append({"name": "health_check", "status": "running", "detail": ""})
        health = _health_check(containers)
        steps[-1] = {
            "name": "health_check",
            "status": "ok",
            "detail": f"{health['healthy_count']}/{health['total']} healthy",
        }
        steps.append({"name": "logs", "status": "running", "detail": ""})
        log_result = await _compose_logs(project, tail=30)
        logs = log_result.get("logs", "")
        steps[-1] = {
            "name": "logs",
            "status": "ok" if log_result.get("success") else "fail",
            "detail": log_result.get("error") or f"Collected {len(logs)} chars of logs",
        }
        steps.append({"name": "system_resources", "status": "running", "detail": ""})
        try:
            import psutil

            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
            steps[-1] = {"name": "system_resources", "status": "ok", "detail": f"CPU {cpu}%, Mem {mem}%, Disk {disk}%"}
        except ImportError:
            steps[-1] = {"name": "system_resources", "status": "skip", "detail": "psutil not installed"}
        issues = [f"{u['name']}: {u.get('reason', 'unknown')}" for u in health.get("unhealthy", [])]
        suggestions = []
        if health["healthy_count"] < health["total"]:
            suggestions.append("Restart unhealthy services with `docker compose restart`")
            suggestions.append("Check container logs for ERROR/FATAL patterns")
        return {
            "success": True,
            "operation": operation,
            "summary": f"Diagnosis for {project}: {len(issues)} issue(s)",
            "steps": steps,
            "data": {
                "project": project,
                "health": health,
                "issues": issues,
                "logs_preview": logs[:2000],
                "suggestions": suggestions,
            },
        }

    elif operation == "rollback":
        if not project:
            return {
                "success": False,
                "operation": operation,
                "summary": "Missing project name",
                "steps": [],
                "data": {},
            }
        steps.append({"name": "down", "status": "running", "detail": ""})
        result = await _compose_down(project=project, volumes=remove_volumes)
        steps[-1] = {
            "name": "down",
            "status": "ok" if result.get("success") else "fail",
            "detail": result.get("message", result.get("error", "")),
        }
        done = bool(result.get("success"))
        kept = "volumes deleted" if remove_volumes else "volumes kept"
        return {
            "success": done,
            "operation": operation,
            "summary": f"Rolled back {project} (containers removed, {kept})"
            if done
            else f"Rollback of {project} failed: {result.get('error', 'unknown error')}",
            "steps": steps,
            "data": {"project": project},
        }

    return {
        "success": False,
        "operation": operation,
        "summary": f"Unknown operation: {operation}",
        "steps": steps,
        "data": {},
    }
