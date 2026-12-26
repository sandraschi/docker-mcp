# Docker MCP (MCPB bundle)

Docker for AI apps: containers, images, volumes, networks, Compose, backups, Docker Desktop

## Usage

Open the `.mcpb` file with Claude Desktop. The bundle is named `schip-mcp-docker` inside, so it replaces an older
version of itself. For other MCP clients see INSTALL.md in the repository.

## Tools

- **agentic_container_workflow**: Ask an LLM for a step-by-step plan of a container workflow. It runs nothing itself.
- **agentic_workflow**: Multi-step Docker agentic workflows.
- **build_image**: Build an image from a Dockerfile. Returns when the build has finished.
- **compose_operations**: Docker Compose CRUD and debug operations.
- **connect_container_to_network**: Connect a container to a network.
- **container_analyze**: Analyze a container's health, resource trends, and recommend actions.
- **create_gpu_container**: Create and start a GPU-accelerated Docker container.
- **create_network**: Create a new Docker network.
- **create_volume**: Create a new Docker volume.
- **disconnect_container_from_network**: Disconnect a container from a network.
- **docker_backup**: Backup and restore Docker resources.
- **docker_containers_card**: List containers as a Prefab card (fleet list/status surface).
- **docker_daemon_recover**: Recover a hanging Docker daemon by force. All running containers stop.
- **docker_daemon_restart**: Gracefully restart Docker Desktop with docker desktop restart. All running containers stop.
- **docker_desktop_status**: Check Docker Desktop daemon health with hang detection and auto-recovery.
- **docker_desktop_status_card**: Docker Desktop / daemon status as a Prefab card.
- **docker_desktop_update**: Fix Docker Desktop update elevation errors. Stops and restarts Docker Desktop.
- **docker_images_card**: Image inventory as a Prefab card.
- **docker_system_info_card**: Engine system info as a Prefab card.
- **execute_in_container**: Execute a command in a running Docker container.
- **get_container_gpu_info**: Get GPU information for a running container.
- **get_container_logs**: Retrieve logs from a Docker container with various filtering options.
- **get_container_resources**: Show the CPU, memory and process limits set on a container. null means no limit.
- **get_container_stats**: Measure a running container's CPU, memory, network and disk use once (takes about 2 seconds).
- **get_disk_usage**: Get detailed Docker disk usage information.
- **get_docker_status_tool**: Get the current status of the Docker daemon and related services.
- **get_gpu_info**: Get detailed information about a specific GPU.
- **get_image_history**: Get the history of a Docker image.
- **get_system_info**: Get comprehensive Docker system information.
- **image_compare**: Compare two Docker images and show their differences.
- **inspect_container**: Show a container's configuration: image, state, ports, networks, mounts, labels, restart policy.
- **inspect_network**: Inspect a Docker network.
- **inspect_volume**: Inspect a Docker volume.
- **list_containers**: List Docker containers with optional filtering.
- **list_gpus**: List all available NVIDIA GPUs and their current status.
- **list_images**: List Docker images with filtering options.
- **list_networks**: List Docker networks with optional filtering.
- **list_volumes**: List Docker volumes with filtering options.
- **manage_container**: Create, start, stop, restart, pause, unpause or remove a container.
- **monitor_gpu_usage**: Monitor GPU usage in real-time for a specified duration.
- **parse_duration**: Parse a duration string into seconds.
- **prune_images**: Remove unused Docker images.
- **prune_system**: Prune unused Docker system resources.
- **prune_volumes**: Remove unused Docker volumes.
- **pull_image**: Pull an image from its registry and say whether the local copy changed.
- **push_image**: Upload a local image to its registry. This publishes it and replaces the tag there.
- **reconnect_docker**: Attempt to reconnect to the Docker daemon.
- **remove_network**: Remove a Docker network by ID or name.
- **remove_volume**: Remove a Docker volume.
- **search_images**: Search Docker Hub for images.
- **tag_image**: Tag a Docker image.

## Requirements

- Python 3.12+
- uv
