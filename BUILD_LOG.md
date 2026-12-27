# Build log

Running record of installer / bundle builds, failures, and fixes.

## 2026-12-26 - v3.6.0

Built in a fresh clone of `9b059b6` with Python 3.12: installer 39.5 MB, backend 36.9 MB, bundle 439 KB. The shell exe does not
need `VCRUNTIME140.dll` (import table checked, BUG-139).

| # | Problem | Fix |
|---|---------|-----|
| 1 | `backend.rs` ended every program that held its port, with a UAC prompt if needed. | It ends only leftover `docker-mcp-backend.exe` processes, and only when the port is taken. Docker Desktop has a program named `docker-mcp.exe`: never match by a shorter name. |
| 2 | The installed app had an empty Examples page and no skill: the code looked for the folders next to the source file, and started examples with `sys.executable`, which is the backend itself in a frozen app. | The spec bundles `examples/` and `skills/`; the code uses `_MEIPASS`; `run_server.py --run-example <name.py>` runs one example. |
| 3 | The spec stripped the metadata that `opentelemetry` needs. | `copy_metadata("opentelemetry-api")`. |
| 4 | The bundle guides and examples named tools and parameters that do not exist. | Rewritten and checked against the schemas of the running server. |
| 5 | CI could not run: its `uv sync --group dev` installed neither ruff nor pytest, the test folder failed the lint, and the browser tests started a module that does not exist and had no Playwright package. | `dev` group completed, tests cleaned, `web_sota/playwright.config.ts` starts the real backend and the pages. Set `E2E_BACKEND_PORT` and `E2E_FRONTEND_PORT` to run it next to a dev stack. |
| 6 | `npx playwright install` with a global Playwright removes browser versions of other installs. | Set `PLAYWRIGHT_SKIP_BROWSER_GC=1` first. |
| 7 | First screen test (2026-12-27) stopped: the app started a 3.4.0 backend. Installers up to June 2026 put `docker-mcp-backend.exe` beside the app, updates and the uninstaller leave it there, and `backend.rs` looked there first. | `backend.rs` looks only in `resources\`; the installer deletes the old copy. Tested by updating over such a folder. |
| 8 | With `DOCKER_HOST` set and unreachable, the server used the local Docker, while Compose followed `DOCKER_HOST`. | The local pipes are tried only without `DOCKER_HOST`. |
| 9 | Without Docker, pages showed raw Python errors, and Reports and Compose hid the failure. The sidebar did not scroll. | One plain message on every page; the sidebar scrolls. |

Installer test in Windows Sandbox on 2026-12-27: 13 of 13 phases, first start, complete stop, start after a crash, and the
update from the published 3.5.0 installer. The sandbox has no Docker, so the pages were tested there without an engine;
with an engine they were tested from the packaged backend in a browser.

Checked with the packaged backend: all 51 tools over stdio except the ones below, all GET routes, 19 pages,
the skill, an example dry run, and the bundle from a clean unpack.

Not run against a real engine, only with stand-ins in unit tests: `docker_daemon_restart`,
`docker_daemon_recover`, `docker_desktop_update`, `prune_images`, `prune_volumes`, `prune_system`, `pull_image`.
Writing those tests showed that `prune_system` answered "success" when every part had failed, and that
`docker_daemon_recover` listed programs as ended without checking. Both fixed.

## 2026-10-06 (later) - dual transport, stdout fix, release assets

Rebuilt both artifacts and replaced the assets on the `v3.5.0` release
(`docker-mcp-3.5.0.mcpb`, `docker-mcp-3.5.0-setup.exe`). The release had no assets before.

| # | Problem | Fix |
|---|---------|-----|
| 1 | **JSON log lines went to stdout in stdio mode**, corrupting the MCP JSON-RPC stream. This also affected the `.mcpb` shipped earlier the same day. | `logging_config.py` console handler writes to stderr. |
| 2 | Sidecar `run_server.py` was HTTP-only, so the installed `docker-mcp-backend.exe` could not be registered in an IDE over stdio. | Same contract as arxiv-mcp: HTTP by default (Tauri spawn), stdio on `--stdio` or `MCP_TRANSPORT=stdio`, without the web bridge on 10807 (`dockermcp.server.main(web_bridge=False)`). |
| 3 | No test proved the server speaks MCP over stdio; the earlier launch checks only showed a process staying alive. | `scripts/smoke_stdio.py` does a real `initialize` + `tools/list` handshake and fails on any non-JSON-RPC stdout. `native/build.ps1` runs it against the frozen exe; verified against the packed `.mcpb` from a clean unpack (43 tools). |
| 4 | Packed `.mcpb` included two stale `pyproject.toml.bak_*` files. | `*.bak*` added to `.mcpbignore`. |
| 5 | Stdio instances ran a second full stack next to the running app/dev backend, so the dashboard activity log missed their calls (fleet SOTA_REQUIREMENTS 2.3 requires proxying). | `docker_mcp/daemon_probe.py`: before any Docker/tool init, proxy to a running backend (`DOCKER_MCP_API_URL`, else 127.0.0.1:11240, then 10807) only if `/api/health` is 200 within 2 s with `service=docker-mcp, status=healthy` AND `/mcp` initialize is 200 within 3 s; hung/foreign/dead listeners fall back to standalone. Opt-out `DOCKER_MCP_NO_PROXY=1`. 9 pytest cases (`tests/test_daemon_probe.py`); verified end to end with the frozen exe as daemon and as `--stdio` client (daemon `/mcp` requests 0 to 6). |

Not done: CUA install/launch/uninstall smoke test. The release tag `v3.5.0` still points at an older commit than these binaries.

## 2026-10-06 - v3.5.0 rebuild (MCPB + Tauri NSIS)

Artifacts:

| Artifact | Path | Size |
|----------|------|------|
| NSIS installer | `dist/Docker MCP_3.5.0_x64-setup.exe` | 39.7 MB |
| Frozen backend (embedded) | `dist/docker-mcp-backend.exe` | 35.5 MB |
| MCPB | `dist/schip-mcp-docker-v3.5.0.mcpb` | 258 KB |

Gates passed: ruff, tsc, biome ci, PyInstaller frozen-binary smoke (`GET /api/health` and
`GET /api/v1/diagnostics` both 200), MCPB import-isolation / AST / pollution / launch checks.
Not run: CUA install/launch/uninstall smoke test (`just cua-nsis-test`).

### Problems found in the Phase 1 audit and fixed before building

| # | Problem | Fix |
|---|---------|-----|
| 1 | `native/build.ps1` copied the developer's real `.env` into `resources/` and the installer. Leaks personal API keys to every user. | Bundle `.env.example` only; build fails if it is missing. |
| 2 | `build.ps1` ran `uv run pyinstaller`, which can resolve to the global uv tool env and freeze a backend with no project deps. | Use `.venv\Scripts\pyinstaller.exe`; pre-kill orphan backend and remove stale exe. |
| 3 | `native/src/main.rs` had its own `start_backend` that spawned the child directly: no `free_port`, no `PORT` env, no health poll. The audited `backend.rs::spawn_backend` was dead code. | `start_backend` now calls `spawn_backend`. Child killed on `Exit` and `ExitRequested`. |
| 4 | `backend.rs::free_port` was a single `taskkill` by port with a 500 ms sleep. | Multi-layer kill (image name, port, UAC escalation), self-PID excluded, polls up to 240 s. Added a 30x2 s TCP health loop. |
| 5 | Operator backend used the dev backend port 10807 (side-by-side rule). | Claimed `docker-mcp-native` (frontend 11239, backend 11240) via `fleet-gate/claim_ports.py`. Backend port set in `backend.rs`, `tauri.conf.json` (`VITE_API_BASE` + CSP), `build.ps1`, `scripts/cua-nsis-config.json`. `web_sota/src/lib/api.ts` is now `VITE_API_BASE`-driven (dev default 10807). |
| 6 | Spec missed `joserfc` / `cachetools` hiddenimports; `run_server.py` missed `_datetime` / `mcp.types` eager imports. | Added. |
| 7 | `mcpb/run_server.py` was the Tauri HTTP sidecar launcher (`--http` required), so the MCPB could not serve Claude Desktop over stdio and failed the import-isolation check. | Now a stdio launcher for `dockermcp.server:main`. |
| 8 | `dockermcp.mcp_instance` imports sibling package `docker_mcp`; `mcpb/pack.ps1` staged only `dockermcp`. | `pack.ps1` stages `docker_mcp` too. |
| 9 | Pre-existing: ruff S310 (`file:` URLs reachable in `web_queries.py` HTTP helpers) and biome format/import-order errors blocked the pre-commit hook. | http(s) scheme guard; biome safe fixes. |

### Known leftovers

- `mcpb/pyproject.toml.bak_20260827_*` are packed into the .mcpb (add `*.bak*` to `.mcpbignore`).
- `mcpb/pyproject.toml` still says name `schip-mcp-docker`, version 3.3.0; manifest says 3.5.0.
- 3-4-100 prompt check fails (non-blocking): `examples.json` has no entries.
- The stdio server (`dockermcp.server.main`) still starts its FastAPI bridge on 10807 in a thread.
