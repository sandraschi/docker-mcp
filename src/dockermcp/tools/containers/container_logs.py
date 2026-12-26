"""
Container logs functionality for Docker MCP.

This module provides tools for streaming container logs in real-time with
support for filtering by time, stream type, and more. It follows FastMCP 2.12+
standards for tool registration and error handling.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import docker
from docker.errors import APIError, DockerException, NotFound
from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field, field_validator

from dockermcp.annotations import READ_ONLY
from dockermcp.logging_config import logger
from dockermcp.mcp_instance import mcp

from .models import ContainerLogsResponse


class LogStreamType(StrEnum):
    """Log stream types for container logs."""

    STDOUT = "stdout"
    STDERR = "stderr"
    ALL = "all"


class ContainerLogsRequest(BaseModel):
    """Request model for container logs."""

    container_id: str = Field(..., description="ID or name of the container")
    follow: bool = Field(False, description="Follow log output (like tail -f)")
    tail: int | str = Field("100", description="Number of lines to show from the end (e.g., '100', 'all')")
    since: str | None = Field(None, description="Show logs since this timestamp (ISO 8601) or relative (e.g., 5m, 2h)")
    until: str | None = Field(None, description="Show logs before this timestamp (ISO 8601) or relative time")
    timestamps: bool = Field(False, description="Include timestamps in the log output")
    stream_type: str = Field("all", description="Which log streams to include (stdout, stderr, or all)")
    timeout: int = Field(60, ge=1, le=3600, description="How long to follow, in seconds (follow only, 1-3600)")

    @field_validator("tail")
    @classmethod
    def validate_tail(cls, v: int | str) -> int | str:
        """Accept a line count or "all"."""
        if str(v).strip() != "all" and not str(v).strip().isdigit():
            raise ValueError(f"Invalid tail: {v}. Must be a number of lines or 'all'")
        return v

    @field_validator("stream_type")
    @classmethod
    def validate_stream_type(cls, v: str) -> str:
        """Validate the stream_type parameter."""
        try:
            return LogStreamType(v.lower()).value
        except ValueError:
            valid_types = [e.value for e in LogStreamType]
            raise ValueError(f"Invalid stream_type: {v}. Must be one of: {', '.join(valid_types)}") from None


def _tail_value(tail: int | str) -> int | str:
    """Docker SDK wants an int or 'all'; it silently treats a numeric string as 'all'."""
    return int(tail) if str(tail).strip().isdigit() else "all"


def _point_in_time(value: str | None) -> datetime | None:
    """Turn '5m', '1h30m' or an ISO 8601 timestamp into the naive UTC datetime the Docker SDK wants."""
    if not value or value == "now":
        return None
    from dockermcp.tools.system.system_management import parse_duration_string

    try:
        return datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=parse_duration_string(value))
    except ValueError:
        moment = datetime.fromisoformat(value)
        return moment.astimezone(UTC).replace(tzinfo=None) if moment.tzinfo else moment


class LogEntry(BaseModel):
    """A single log entry with timestamp and stream information."""

    timestamp: str
    stream: str
    line: str


@mcp.tool(annotations=READ_ONLY)
async def get_container_logs(params: ContainerLogsRequest) -> ContainerLogsResponse:
    """
    Retrieve logs from a Docker container with various filtering options.

    This function provides a flexible interface for retrieving container logs with support for:
    - Real-time log following (like tail -f)
    - Time-based filtering (since/until)
    - Stream filtering (stdout/stderr)
    - Configurable output format

    Args:
        params: ContainerLogsRequest containing log retrieval parameters

    Returns:
        ContainerLogsResponse with the log data and metadata
    """
    try:
        # Initialize Docker client
        client = docker.from_env()

        try:
            container = client.containers.get(params.container_id)
        except NotFound as e:
            return ContainerLogsResponse.error_response(
                container_id=params.container_id,
                error=f"Container not found: {e!s}",
                message=f"Container {params.container_id} not found",
            )

        # Prepare log parameters
        log_params = {
            "stdout": params.stream_type in [LogStreamType.STDOUT, LogStreamType.ALL],
            "stderr": params.stream_type in [LogStreamType.STDERR, LogStreamType.ALL],
            "follow": params.follow,
            "tail": _tail_value(params.tail),
            "since": _point_in_time(params.since),
            "until": _point_in_time(params.until),
            "timestamps": True,  # for the entries' own timestamp field
        }

        # Clean up None values
        log_params = {k: v for k, v in log_params.items() if v is not None}

        # Get logs
        if params.follow:
            # For following logs, collect logs for a limited time
            raw_logs = await _follow_logs(container, log_params, params.timeout)
            logs = _log_entries(raw_logs, params)

            return ContainerLogsResponse.success(
                container_id=params.container_id, logs=logs, message=f"Collected {len(logs)} log entries"
            )
        else:
            # For one-time log retrieval
            try:
                raw_logs = await asyncio.to_thread(container.logs, **log_params)
                logs = _log_entries(raw_logs, params)

                return ContainerLogsResponse.success(
                    container_id=params.container_id, logs=logs, message=f"Retrieved {len(logs)} log entries"
                )
            except APIError as e:
                raise ToolError(f"Failed to get logs: {e!s}") from e

    except (DockerException, APIError) as e:
        error_msg = f"Docker error: {e!s}"
        logger.error(error_msg, exc_info=True)
        return ContainerLogsResponse.error_response(
            container_id=params.container_id, error=error_msg, message="Failed to retrieve container logs"
        )
    except Exception as e:
        error_msg = f"Unexpected error: {e!s}"
        logger.error(error_msg, exc_info=True)
        return ContainerLogsResponse.error_response(
            container_id=params.container_id, error=error_msg, message="An unexpected error occurred"
        )


def _log_entries(raw_logs: bytes, params: ContainerLogsRequest) -> list[dict[str, str]]:
    """Split Docker's "<timestamp> <text>" lines into entries.

    With stream_type "all" Docker mixes both streams, so the entries say "all" too.
    """
    entries = []
    for raw_line in raw_logs.decode("utf-8", errors="replace").splitlines():
        timestamp, _, text = raw_line.partition(" ")
        if text.strip():
            line = raw_line if params.timestamps else text
            entries.append({"timestamp": timestamp, "stream": params.stream_type, "line": line})
    return entries


async def _follow_logs(container: Any, log_params: dict[str, Any], timeout: int) -> bytes:
    """Collect log output until the container stops, 1000 chunks arrived, or the time is up."""
    stream = container.logs(**log_params, stream=True)
    chunks: list[bytes] = []

    def read() -> None:
        for chunk in stream:
            chunks.append(chunk)
            if len(chunks) >= 1000:
                break

    try:
        await asyncio.wait_for(asyncio.to_thread(read), timeout=timeout)
    except TimeoutError:
        logger.info(f"Stopped following after {timeout} seconds")
    finally:
        stream.close()  # also ends the reading thread
    return b"".join(chunks)


# Register the tool with MCP
__all__ = ["get_container_logs"]
