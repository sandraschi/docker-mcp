"""OpenAI-compatible sampling handler: lets ctx.sample() use Ollama / LM Studio."""

from __future__ import annotations

from typing import Any

import httpx

from docker_mcp.config import SamplingConfig


def _text(content: Any) -> str:
    """Text of a sampling message; content can be one block or a list of blocks."""
    blocks = content if isinstance(content, list) else [content]
    return "\n".join(block.text for block in blocks if getattr(block, "text", None))


class DockerSamplingHandler:
    """Answer MCP sampling requests with a local OpenAI-compatible server.

    FastMCP calls handler(messages, params, context) and accepts plain text back.
    """

    def __init__(self, config: SamplingConfig) -> None:
        self.config = config

    async def __call__(self, messages: list[Any], params: Any, context: Any) -> str:
        del context
        chat: list[dict[str, str]] = []
        system_prompt = getattr(params, "systemPrompt", None)
        if system_prompt:
            chat.append({"role": "system", "content": system_prompt})
        chat.extend({"role": message.role, "content": _text(message.content)} for message in messages)

        headers: dict[str, str] = {}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        # The trailing slash keeps the /v1 part of the base URL when the path is joined.
        base_url = self.config.base_url.rstrip("/") + "/"
        async with httpx.AsyncClient(base_url=base_url, headers=headers, timeout=120.0) as client:
            response = await client.post("chat/completions", json={"model": self.config.model, "messages": chat})
            if response.status_code == 404:
                raise RuntimeError(
                    f"{base_url} does not have the model '{self.config.model}'; "
                    "set DOCKER_MCP_SAMPLING_MODEL to a model that is installed there"
                )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"] or ""
