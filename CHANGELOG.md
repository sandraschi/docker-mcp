# Changelog

## [3.6.0] - 2026-12-26

### Security and data safety
- `docker_desktop_update` with `full_wipe` deletes every image, container and volume. It now runs only with
  `confirm_data_loss="delete all docker data"`; the server no longer recommends it as an ordinary fix.
- `agentic_workflow` rollback keeps the project's volumes. It deleted them, with all data, on every rollback;
  now only `remove_volumes=true` does.
- The web chat had a fixed default password that was printed in the help page. It is gone. The backend listens on this
  computer only; set `MCP_USER` and `MCP_PASS` to ask for a login.
- The desktop app no longer kills whichever program holds its port, and no longer asks for administrator rights to do so.
- `prune_system` answers with an error that names each part that failed; it said "success" even when all had failed.
- `docker_daemon_recover` lists only programs that it really ended.

### Added
- Eight tools that were documented but never reachable: `manage_container`, `inspect_container`, `get_container_stats`,
  `get_container_resources`, `pull_image`, `build_image`, `push_image`, `compose_operations`. The server has 51 tools.
- `search_images` and `image_compare` give real results; `agentic_workflow` deploy takes `project_dir`.
- The installer asks whether to register the server in the AI apps it finds. `/NOMCP` skips it.
- `GET /api/v1/request-log`: the requests the backend received, for the installer test.

### Fixed
- AI chat works: it failed with a login error and could not read the answer. A missing model or a stopped provider is
  shown as an error.
- An update over an installation from June 2026 or older kept starting the old backend. The app uses only its own
  backend now, and the installer removes the old one.
- With `DOCKER_HOST` set, the server used the local Docker when the chosen one did not answer, so a prune could hit the
  wrong computer. It now reports the failure instead.
- Without Docker, every page says that Docker is not running; pages showed Python errors, Reports and Compose nothing.
- The sidebar scrolls in a low window; its last entries were out of reach.
- Volumes page: showed "0 in use" for every volume.
- Prune previews list what would really be removed.
- `docker_desktop_status_card` said "OK" for a stopped engine; planner and LLM tools claimed success without a result.
- `execute_in_container` returns the exit code and stops at its timeout; log `tail` and `since` work; the GPU list works;
  `1h30m` is read as 90 minutes.
- Installed app: the Examples page was empty and the skill resource was missing.
- Compose file scan of a large folder takes about 10 s instead of 34 s.
- The guides and examples in the Claude Desktop bundle named tools that do not exist.

### Changed (2026-12-23)
- The installed app's backend port is now 11292 (was 11240, which the fleet registry gave to
  universal-actuator-mcp). Registered as `docker-mcp-native`. The stdio server looks for the
  installed app on 11292, so an app installed before this change is only found with
  `DOCKER_MCP_API_URL=http://127.0.0.1:11240`.

### Added (2026-10-03 session)
- **List/card views + export everywhere**: containers/images/networks/volumes pages with richer columns (age, size, ports/network chips, compose project, gateway), sort, filters (state/tag/driver/origin/usage), CSV/JSON export of the filtered set.
- **Image provenance**: fleet-local vs Docker Hub/GHCR/lscr/GCR classification with fleet-repo match, Hub + GitHub links, in-use badges, origin/usage filters.
- **Image "What is this?" brief**: `GET /api/images/brief?ref=` (Docker Hub description + GitHub repo meta/README excerpt, 10-min cache) on the detail page.
- **Image pull with freshness**: `POST /api/images/pull` compares ids before/after (`already_current` vs `updated`); Pull buttons on list/cards/detail.
- **Container actions inline**: start/stop/restart buttons on containers list + cards.
- **Cleanup + reports**: `GET /api/junk` (dangling/unused/large/old images, stopped containers, unused volumes via `df` RefCount, unused networks) and `/reports` page with Markdown/JSON export and deep links.
- **Compose files preload**: `GET /api/compose/files` scans the fleet repos folder (service counts, 5-min cache, `?refresh=true`); compose page section with search/sort/export/Analyze/Up/Down and running badges; `project_dir` passthrough on up/down.
- **Fleet repos setting**: `GET/PUT /api/settings/fleet` + Settings UI; persisted `~/.docker-mcp/settings.json`, `DOCKER_MCP_FLEET_ROOT` override.
- **MCP Streamable HTTP at `/mcp`**: verified handshake (initialize → tools/list → tools/call, 43 tools); combined parent+MCP lifespan in `server.py`.
- **Dashboard progressive loading**: per-section fetches + skeletons, no global spinner; AI Command renamed AI Chat; dropped duplicated quick actions.

### Changed
- `list_images` uses raw `/images/json` (docker-py `list()` = one full inspect per image: 44 hidden calls, 31s → ~11s); image usage map from list attrs (zero extra calls).
- `dashboard_sync` aggregate gains `volumes_count`/`networks_count`; networks list inspects for real container counts + gateway (list API never populates `Containers`).
- Compose scan skips `_upstream`/`_archives`.

### Fixed
- `POST /mcp` 405 (no route; StaticFiles fallthrough) — now serves MCP Streamable HTTP.
- Daemon list stalls from a container with broken network-endpoint state (case 2026-10-03: `tailscale-mcp-server`, empty endpoints; `docker rm` + recreate via compose; stopping is NOT enough — stopped records still poison list).

### Added
- **Dashboard quick actions**: Overview hero CTA **Run MCP tools** plus a button row for MCP Tools, AI Command, Containers, Images, Volumes, Networks, Compose, Event logs, Diagnose, Backup, Prune unused, Daemon status, and Recover Docker.
- **MCP tool runner UI**: `GET/POST /api/tools` and `GET/POST /api/tools/{name}` with JSON Schema forms. Catalog at `/tools`; runner at `/tools/:name`. Destructive tools require confirm.
- **Resource pages**: volumes and networks list + inspect; container start/stop/restart; image inspect/history; compose analyze from uploaded YAML.
- **REST coverage**: `/api/volumes`, `/api/networks`, `/api/containers/{id}` lifecycle, `/api/images/inspect`, `/api/disk` (background `df()`), `/api/v1/diagnostics`.

### Changed
- Dashboard no longer blocks on `docker system df`. Health poll is 15s; docker status at most 30s.
- Tools catalog button label: **Run tool** (was Open UI).
- **Tool harness copy**: Tools page and dashboard explain why MCP tools use one schema-driven UI (parity with agents, no drift) vs browse pages for tables/inspect.
- **Fleet pattern**: `mcp-central-docs/patterns/MCP_TOOL_HARNESS_WEBAPP.md` (pilots: database-operations-mcp, virtualization-mcp).

### Fixed
- Nested diagnostics routes never registered (`/api/v1/diagnostics` 404).
- Uvicorn access log spam from `/api/health` and `/api/docker/status` (probe filter + poller cleanup).
- Fast container/image lists no longer call `container.image` (that path was ~10s+ on Docker Desktop Windows).

## [3.5.0] - 2026-06-24 (Session 2)

### Added
- **Provider auto-discovery in chat settings**: Settings panel calls `GET /api/llm/providers` on open, shows reachable status dot, model dropdown populated from selected provider's models. Fallback to text input when no providers found.
- **Agentic chat mode (`mode: "agentic"`)**: Backend streams SSE events (`text`, `tool_call`, `tool_result`, `done`). Frontend renders expandable tool call cards with tool name, params, timing, result preview, and success/failure status.
- **`agentic_workflow` MCP tool**: Four multi-step workflows — `deploy_compose` (up + health check + rollback suggestion), `cleanup` (prune images/volumes/networks in dependency order), `diagnose` (container states + logs + system resources + suggestions), `rollback` (down + remove volumes).
- **`image_compare` MCP tool**: Compare two Docker images — diffs layers (added/removed/shared), environment variables, entrypoint, CMD, exposed ports, labels, working directory, and user.
- **`container_analyze` MCP tool**: Analyze container health — restart count, exit code, recent log error patterns, memory limit, CPU shares, restart policy, port/volume counts, actionable recommendations.
- **`docker_images_card` Prefab tool**: Image inventory as a visual card with total/tagged badges, tag, size, and ID for each image.
- **`docker_backup` MCP tool**: Backup/restore Docker resources — `save_image`/`load_image` (export/import images as .tar), `backup_volume`/`restore_volume` (volume data as .tar.gz), `export_compose` (full project archive: config + container list + images).
- **Compose file analysis**: YAML parser (`compose_analysis.py`) extracts services, images, volumes, networks, ports, dependencies, build contexts, healthchecks. Accessible via `POST /api/compose/analyze` and the compose frontend.
- **Compose REST API**: Six new endpoints — `GET /api/compose/projects`, `GET /api/compose/ps`, `POST /api/compose/up`, `POST /api/compose/down`, `GET /api/compose/logs`, `GET /api/compose/config`.
- **Compose frontend page** (`/compose`): Project list with running/stopped indicators, container per-project view, up/down toggles, config viewer, logs viewer, file picker for external compose file analysis.
- **Tauri file dialog**: `tauri-plugin-dialog` in Cargo.toml and `dialog:allow-open` capability. Compose page uses `@tauri-apps/plugin-dialog`'s `open()` with `.yml`/`.yaml` filter; browser fallback via `<input type="file">` and manual path input.
- **SKILL.md file-based loading**: `fleet_surface.py` now reads `skills/docker-mcp/SKILL.md` at runtime instead of a hardcoded string.
- **Tauri dialog plugin**: `tauri-plugin-dialog` registered in Rust main.rs.

### Fixed
- **Duplicate `/api/llm/providers` route**: Two `@app.get("/api/llm/providers")` definitions in `web.py` — the second (manual probe) shadowed the first (manager-based). Removed the duplicate; kept the manager-based version.
- **Missing `import json` and `AsyncGenerator`**: Added to `web.py` for structured SSE event streaming.

### Changed
- **Version**: 3.3.1-beta → 3.5.0 (`__init__.py`, `manifest.json`, `justfile`)
- **`justfile` `mcpb-pack` recipe**: Uses `{{ver}}` variable instead of hardcoded `v3.3.0`.
- **Image `__init__.py`**: Exports `ImageCompareResult` for schema tooling.

## [3.3.1-beta] - 2026-06-24

### Fixed
- **CSP blocking all WebView fetches**: `"csp": null` in tauri.conf.json → explicit CSP allowing `connect-src http://127.0.0.1:10807`. Tauri 2.0 default CSP blocks all backend connections — this was the root cause of "Failed to fetch" in the installed app. (Documented as fleet pitfall #13 — 45 repos affected.)
- **API_BASE empty in production**: Frontend used relative URLs that resolved to `tauri://localhost/...` instead of `http://127.0.0.1:10807/...`. Now uses absolute URL in production mode.
- **Stale cached backend binary**: `materialize_backend` compared app version stamp to decide whether to re-copy from resources. On rebuild with same version, the old binary persisted. Removed version-caching; always uses fresh resource. (Fleet-wide fix — 11 repos affected.)
- **Missing `app` import**: `customization/server.py` was only 11 lines of path setup — never imported the FastAPI `web_app`. Added `from server import web_app as app`.
- **Relative fetch in tools.tsx**: `fetch('/api/tools')` without API_BASE prefix. Changed to `${API_BASE}/api/tools`.
- **Dashboard error detection**: Only checked HTTP-level fetch errors. Backend returns 200 with `containers_status: "error"` when Docker is down — the error state never triggered. Now checks response body status fields.

### Added
- **Docker triple kill recovery**: `POST /api/docker/recover` endpoint that kills Docker Desktop, com.docker.backend, and vpnkit processes, then restarts Docker Desktop and polls for daemon readiness. (Pattern from DOCKER_WINDOWS_RESILIENCE.md Level 3.)
- **Restart Docker button**: Appears on dashboard when `containers_status === "error"`. Calls the triple kill endpoint.
- **Diagnostics endpoint**: `GET /api/v1/diagnostics` returning backend status, system CPU/memory/disk, tool count.
- **Frontend connection health pattern**: Zustand store with exponential backoff health poll (1s→2s→4s→8s→16s→30s) + Tauri `backend-status` event listener + dynamic topbar indicator + `data-testid` attributes for CUA.
- **Ctrl+Scroll zoom hook**: `useZoom.ts` with {0.8, 1.0, 1.25, 1.5, 2.0, 3.0} levels persisted to localStorage.
- **CUA smoke test**: 9-phase test with pywinauto window find/maximize, OCR WebView bridge verification, nav click-through (4 routes), diagnostics check, and uninstall. Template updated to v3.
- **Help page**: Replaced grid of cards with 4 horizontal tabs: About, Architecture (with ASCII diagram), Usage (quick start, AI command examples, tool categories, troubleshooting), Docker (requirements, daemon hang detection, triple kill, AI optimization, port table).
- **Dashboard hero section**: 3-line "AI-powered Docker management via natural language" description with port info.

### Changed
- `.env` → `.env.example` bundling: `build.ps1` now copies `.env.example` (NOT `.env`) to resources — prevents leaking personal API keys into NSIS installer. First-run copies to `%LOCALAPPDATA%\{identifier}\.env`.
- `cua-smoke.py` v3: Window maximized for consistent nav coordinates, shared window object (avoids PID mismatches).
- Build pipeline: `uv run pyinstaller` → venv pyinstaller (`$Root\.venv\Scripts\pyinstaller.exe`). Global uv tool env lacks project dependencies.

### Removed
- `createDesktopShortcut`/`createStartMenuShortcut` from tauri.conf.json (Tauri 2.0 schema rejects them — they're always shown as NSIS finish page checkboxes).
- Version-based `materialize_backend` caching in backend.rs.

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.3.0] - 2026-06-02

### Added

- **FastMCP 3.3** (`fastmcp>=3.3,<4`) with `DockerSamplingHandler` (Ollama / LM Studio), `on_duplicate=replace`.
- **Fleet surface** (`dockermcp/fleet_surface.py`): MCP prompts, `resource://docker-mcp/skills`, prefab tools (`docker_containers_card`, `docker_desktop_status_card`, `docker_system_info_card`).
- **Web dashboard**: `/logs` page and API (`/api/logs`, stats, export); settings with LLM provider glom and model dropdown.
- **MCPB**: Root `manifest.json` v0.2, `assets/prompts/`, `.mcpbignore`; `just mcpb-pack` → `dist/docker-mcp-v3.3.0.mcpb`.
- **Tauri native**: `native/` scaffold, PyInstaller sidecar, `just build-native` (NSIS + MSI installers).
- **Docs**: Fleet-shaped `README.md`, `docs/CONFIGURATION.md`, `docs/DEVELOPMENT.md`, `docs/TOOLS.md`, `docs/TROUBLESHOOTING.md`.
- **Tests**: `tests/test_web_bridge.py` (health + logs smoke).

### Changed

- **Import architecture**: `docker_context.py`, `tool_registration.py`; slim `tools/__init__.py` (fixes circular imports).
- **`start.ps1` / `web_sota/start.ps1`**: Exit unless `/api/health` returns 200 (no false “Backend ready”).
- **`customization/server.py`**: Restored `from server import web_app as app` for uvicorn.
- **Web build**: `vite-env.d.ts`, `@radix-ui/react-switch`, `VITE_API_BASE` for Tauri production.
- **Removed** legacy `mcpb/` subdirectory (canonical packaging at repo root only).

### Fixed

- Dashboard HTTP 500 when backend failed to bind or wrong process held port 10807.
- FastMCP 3.3 constructor: `on_duplicate_tools` → `on_duplicate`.

## [3.2.0] - 2026-03 (prior)

### Added - Docker Desktop Management Tools

**4 native MCP tools for Docker Desktop daemon management:**

- **`docker_desktop_status(autofix: bool)`** — Health check with hang detection, inventory, disk usage, optional auto-recovery.
- **`docker_daemon_recover()`** — Emergency daemon recovery.
- **`docker_daemon_restart()`** — Graceful daemon restart.
- **`docker_desktop_update(full_wipe: bool)`** — Fix update elevation errors.

Implementation: `src/dockermcp/tools/desktop/` (status, recovery, update modules).

### Changed

- FastMCP requirement raised toward 3.x; Python 3.12+.
- README and project structure updates for desktop tools.

### Previous Changes

- GitHub Actions CI/CD, Dockerfile, docker-compose monitoring stack.
- Structured JSON logging, test layout (unit / integration / e2e).

## [0.1.0] - 2025-09-11

### Added

- Initial Docker MCP server and container management tools.
