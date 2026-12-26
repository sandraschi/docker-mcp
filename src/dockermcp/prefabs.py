"""Prefab-UI card builders for docker-mcp (fleet list/status/stats)."""

from __future__ import annotations

from prefab_ui.components import Badge, Card, CardContent, CardHeader, CardTitle, Metric, Row


def _card(title: str, badges: list[str], rows: list) -> Card:
    """A titled card. Card itself has no title or badges, it silently ignores them."""
    header = CardHeader(children=[CardTitle(title), Row(children=[Badge(label=text) for text in badges])])
    return Card(children=[header, CardContent(children=rows)])


def build_containers_card(result: dict) -> Card:
    """Visual card for container inventory."""
    containers = result.get("containers") or result.get("data", {}).get("containers") or []
    if isinstance(result.get("data"), dict):
        containers = result["data"].get("containers", containers)

    rows = []
    for item in containers[:12]:
        rows.append(
            Row(
                children=[
                    Metric(label="Name", value=str(item.get("name", "-"))[:40]),
                    Metric(label="State", value=str(item.get("state", item.get("status", "-")))),
                    Metric(label="Image", value=str(item.get("image", "-"))[:36]),
                ]
            )
        )
    running = sum(1 for c in containers if str(c.get("state", c.get("status", ""))).lower() == "running")
    return _card(
        "Docker Containers",
        [f"{len(containers)} total", f"{running} running"],
        rows or [Metric(label="Containers", value="0")],
    )


def build_desktop_status_card(result: dict) -> Card:
    """Visual card for Docker Desktop / daemon health."""
    data = result.get("data") or {}
    checks = data.get("checks") or {}
    healthy = data.get("daemon_healthy") is True
    summary = checks.get("container_summary") or {}
    rows = [
        Row(
            children=[
                Metric(label="Daemon", value="OK" if healthy else "Not answering"),
                Metric(label="Running", value=str(summary.get("running", "-"))),
                Metric(label="Stopped", value=str(summary.get("stopped", "-"))),
                Metric(label="Version", value=str((checks.get("docker_version") or {}).get("version", "-"))),
            ]
        )
    ]
    return _card("Docker Desktop Status", ["Healthy" if healthy else "Check daemon"], rows)


def build_images_card(result: dict, limit: int = 12) -> Card:
    """Visual card for image inventory."""
    images = result.get("images") or result.get("data", {}).get("images") or []
    if isinstance(result.get("data"), dict):
        images = result["data"].get("images", images)

    rows = []
    for item in images[:limit]:
        tags = item.get("repo_tags") or item.get("RepoTags") or []
        tag_str = tags[0] if tags else item.get("id", "-")[:19]
        size = item.get("size", item.get("Size", 0))
        size_str = f"{size / 1024 / 1024:.0f}MB" if size > 0 else "-"
        rows.append(
            Row(
                children=[
                    Metric(label="Image", value=str(tag_str)[:48]),
                    Metric(label="Size", value=size_str),
                    Metric(label="ID", value=str(item.get("id", "-"))[:19]),
                ]
            )
        )
    tagged = sum(1 for i in images if i.get("repo_tags", i.get("RepoTags", [])))
    return _card(
        "Docker Images",
        [f"{len(images)} total", f"{tagged} tagged"],
        rows or [Metric(label="Images", value="0")],
    )


def build_system_info_card(result: dict) -> Card:
    """Visual card for engine system info."""
    info = result.get("system_info") or result.get("data", {}).get("system_info") or result
    mem = info.get("memory", {}) if isinstance(info, dict) else {}
    cpu = info.get("cpu", {}) if isinstance(info, dict) else {}
    rows = [
        Row(
            children=[
                Metric(label="Docker", value=str(info.get("docker_version", "-"))),
                Metric(label="CPUs", value=str(cpu.get("cores", info.get("NCPU", "-")))),
                Metric(
                    label="Memory",
                    value=str(mem.get("total_formatted", mem.get("total", "-"))),
                ),
            ]
        )
    ]
    return _card("Docker Engine", ["System"], rows)
