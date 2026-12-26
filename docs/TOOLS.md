# MCP Server

## Quick Config

### Claude Desktop

```json
{
  "mcpServers": {
    "docker-mcp": {
      "command": "uv",
      "args": ["run", "--directory", "D:/Dev/repos/docker-mcp", "python", "-m", "dockermcp"],
      "env": { "PYTHONPATH": "src" }
    }
  }
}
```

Or install the `.mcpb` bundle from the [latest release](https://github.com/sandraschi/docker-mcp/releases/latest) by dragging it onto Claude Desktop.

### Cursor

Settings → MCP → Add server:
```
Name: docker-mcp
Type: stdio
Command: uv run --directory D:/Dev/repos/docker-mcp python -m dockermcp
```

### HTTP (streamable)

```
URL: http://127.0.0.1:10807/mcp
Transport: streamable HTTP (SSE)
```

## Web UI (dashboard)

Open `http://127.0.0.1:10806`.

1. Overview → **Run MCP tools** (hero) or **MCP Tools** in Quick actions / sidebar.
2. Click **Run tool** on a card. Destructive tools (`prune_*`, `remove_*`, recover) ask for confirm.
3. Shortcuts on Overview: Diagnose (`agentic_workflow`), Backup (`docker_backup`), Prune unused (`prune_system`), Daemon status (`get_docker_status_tool`).

REST: `GET /api/tools`, `GET /api/tools/{name}`, `POST /api/tools/{name}` with `{ "arguments": {}, "confirm": true }`.

## Tool Catalog

### Compose

| Tool | Purpose |
|------|---------|
| `compose_operations` | CRUD: list, ps, up, down, logs, build, config, debug |
| `agentic_workflow("deploy_compose")` | Up + health check + rollback suggestion (`project_dir` for a stack Docker does not know yet) |
| `agentic_workflow("cleanup")` | Prune images/volumes/networks in order |
| `agentic_workflow("diagnose")` | States + logs + system resources + suggestions |
| `agentic_workflow("rollback")` | Down; volumes are kept unless `remove_volumes=true` |

### Images

| Tool | Purpose |
|------|---------|
| `list_images` | All images with tags, sizes, OS, arch |
| `pull_image` | Pull from registry; says whether the local copy changed |
| `build_image` | Build from Dockerfile |
| `tag_image` | Tag an image |
| `push_image` | Push to registry |
| `prune_images` | Remove untagged images (`dry_run=true` only lists them; `filters={"dangling": false}` takes every image no container uses) |
| `docker_images_card` | Image inventory as a card |
| `search_images` | Docker Hub search |
| `get_image_history` | Layer history |
| `image_compare(a, b)` | Diff layers, env, entrypoint, cmd, ports, labels, workdir, user |

### Containers

| Tool | Purpose |
|------|---------|
| `list_containers` | All containers with states |
| `manage_container` | Create, start, stop, restart, pause, unpause, remove |
| `get_container_logs` | Logs with tail, since, until, stdout/stderr |
| `execute_in_container` | Run commands; returns output and exit code, stops after `timeout` seconds |
| `get_container_stats` | CPU, memory, network, block IO |
| `inspect_container` | Full container config |
| `container_analyze(id)` | Restart count, exit codes, log errors, recommendations |

### Networks, Volumes, System

| Tool | Purpose |
|------|---------|
| `list_networks` / `create_network` / `inspect_network` / `remove_network` | Network CRUD |
| `connect_container_to_network` / `disconnect_container_from_network` | Network membership |
| `list_volumes` / `create_volume` / `inspect_volume` / `remove_volume` / `prune_volumes` | Volume CRUD |
| `get_system_info` | Docker engine info |
| `get_disk_usage` | Docker disk usage |
| `prune_system` | Remove unused containers, images, networks, volumes, build cache (choose which) |
| `get_container_resources` | Resource limits |
| `parse_duration` | Turn `1h30m` into seconds |

### GPUs (NVIDIA)

| Tool | Purpose |
|------|---------|
| `list_gpus` / `get_gpu_info` / `monitor_gpu_usage` | GPUs of this machine, details, usage over some seconds |
| `create_gpu_container` | Start a container with GPU access |
| `get_container_gpu_info` | GPUs a running container can use |

### Backup & Restore

| Tool | Purpose |
|------|---------|
| `docker_backup("save_image")` | Export image(s) to .tar |
| `docker_backup("load_image")` | Import images from .tar |
| `docker_backup("backup_volume")` | Volume data to .tar.gz |
| `docker_backup("restore_volume")` | Restore volume from .tar.gz |
| `docker_backup("export_compose")` | Full project: config + containers + images |

### Docker Desktop

| Tool | Purpose |
|------|---------|
| `get_docker_status_tool` | Quick check: is the engine reachable, which version |
| `reconnect_docker` | Connect again after Docker was started later |
| `docker_desktop_status` | Health check + hang detection; recovers a hung engine only with `autofix=true` |
| `docker_daemon_recover` | Triple-kill Docker Desktop + backend + vpnkit. All containers stop |
| `docker_daemon_restart` | Graceful daemon restart. All containers stop |
| `docker_desktop_update` | Fix update elevation errors. `full_wipe=true` deletes **every** image, container and volume, so it only runs with `confirm_data_loss="delete all docker data"` |

### Agentic / Sampling

| Tool | Purpose | Requires |
|------|---------|----------|
| `agentic_container_workflow` | Asks an LLM for a step-by-step plan via `ctx.sample()`. It runs nothing itself | Sampling-capable client or Ollama/LM Studio |
| `agentic_workflow` | Deterministic multi-step: deploy, cleanup, diagnose, rollback | Nothing (uses Docker SDK directly) |

### Prefab Cards (in-chat rich UI)

| Tool | Content |
|------|---------|
| `docker_containers_card` | Container inventory with total/running badges |
| `docker_images_card` | Image inventory with tagged/total badges |
| `docker_desktop_status_card` | Daemon health |
| `docker_system_info_card` | Engine version, CPU cores, memory |

### Web API (REST)

The server also exposes a REST API at `http://127.0.0.1:10807/api` for the web dashboard.
See [ARCHITECTURE.md](ARCHITECTURE.md) for the full endpoint list.

## Prompts

| Prompt | Purpose |
|--------|---------|
| `docker_deploy_stack` | Deploy a multi-container stack with dependency ordering |
| `docker_daemon_health_check` | Daemon diagnostics and recovery workflow |

## Resources

| URI | Content |
|-----|---------|
| `resource://docker-mcp/skills` | When to use docker-mcp, workflow order, ports |
| `resource://docker-mcp/capabilities` | Server capabilities summary |

## Transports

| Mode | Config | When |
|------|--------|------|
| stdio | `command` + `args` in MCP config | Claude Desktop, Cursor |
| HTTP SSE | `url: http://127.0.0.1:10807/mcp` | Remote, browser-based clients |
