---
name: docker-mcp
description: Docker containers, images, volumes, networks, Compose, backups and Docker Desktop health through the docker-mcp tools. Use when the user wants to see, start, stop, build, debug, clean up or back up anything in Docker.
---

# Docker-MCP

Use when the user needs Docker container operations, Docker Desktop health, or multi-step deploy workflows.

## Tools (priority order)

1. `get_docker_status_tool` (quick) or `docker_desktop_status` (thorough): engine health first
2. `list_containers`, `inspect_container`, `get_container_logs`, `get_container_stats`: look before you act
3. `manage_container`: create, start, stop, restart, pause, unpause, remove
4. `container_analyze`: why does a container restart or fail?
5. `compose_operations`: list, ps, up, down, logs, build, config, debug. For a stack Docker does not know yet pass `project_dir`
6. `agentic_workflow`: deploy_compose, diagnose, cleanup, rollback
7. `list_images`, `pull_image`, `build_image`, `image_compare`; `list_volumes`, `inspect_volume`; `list_networks`
8. `docker_backup`: save_image, load_image, backup_volume, restore_volume, export_compose
9. `docker_containers_card`, `docker_images_card`, `docker_desktop_status_card`, `docker_system_info_card`: the same as cards
10. `agentic_container_workflow`: asks an LLM for a plan; it runs nothing itself

## Ask the user first

- `docker_daemon_restart`, `docker_daemon_recover`, `docker_desktop_update`: all running containers stop
- `remove_volume`, `prune_volumes`, `compose_operations` down with `volumes=true`, `agentic_workflow` cleanup, or
  rollback with `remove_volumes=true`: data is deleted for good. `prune_images` and `prune_volumes` have `dry_run=true`
- `push_image` publishes and replaces the tag in the registry
- `docker_desktop_update` with `full_wipe=true` deletes every image, container and volume. Never suggest it as a first
  step, and never fill in the confirmation phrase yourself

## Webapp

- Event logs: `/api/logs` (fleet ring buffer)
- Settings: LLM glom-on via `/api/llm/providers` (Ollama 11434, LM Studio 1234)

## Ports

- MCP HTTP: 10807 (env `MCP_PORT`); the installed desktop app uses 11292
- Web UI: 10806 (Vite dev)
