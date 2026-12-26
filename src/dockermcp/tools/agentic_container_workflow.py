"""Plan a container workflow with the client's LLM, or a local one, through MCP sampling."""

import logging

from fastmcp import Context

from dockermcp.annotations import READ_ONLY
from dockermcp.mcp_instance import mcp

logger = logging.getLogger(__name__)


def build_success_response(**kwargs) -> dict:
    return {
        "success": True,
        "operation": kwargs.get("operation", "unknown"),
        "summary": kwargs.get("summary", "Operation completed"),
        "result": kwargs.get("result", {}),
        "next_steps": kwargs.get("next_steps", []),
        "suggestions": kwargs.get("suggestions", []),
        "sampling_used": kwargs.get("sampling_used", False),
    }


def build_error_response(**kwargs) -> dict:
    return {
        "success": False,
        "error": kwargs.get("error", "Unknown error"),
        "error_code": kwargs.get("error_code", "UNKNOWN_ERROR"),
        "message": kwargs.get("message", "An error occurred"),
        "recovery_options": kwargs.get("recovery_options", []),
        "urgency": kwargs.get("urgency", "medium"),
        "sampling_used": False,
    }


@mcp.tool(annotations=READ_ONLY)
async def agentic_container_workflow(
    workflow_prompt: str, available_tools: list[str], max_iterations: int = 5, context: Context | None = None
) -> dict:
    """
    Ask an LLM for a step-by-step plan of a container workflow. It runs nothing itself.

    Uses the MCP client's LLM if the client supports sampling, otherwise the configured
    Ollama / LM Studio server (DOCKER_MCP_SAMPLING_BASE_URL, DOCKER_MCP_SAMPLING_MODEL).
    To carry out a deploy, cleanup or diagnosis use agentic_workflow.

    Args:
        workflow_prompt: Description of the container workflow to plan
        available_tools: Tool names the plan may use
        max_iterations: Maximum number of steps in the plan (default: 5)

    Returns:
        The plan in result.final_output, or success=false if no LLM could be reached

    Example:
        agentic_container_workflow(
            workflow_prompt="Deploy my web application stack",
            available_tools=["pull_image", "create_network", "manage_container"],
        )
    """
    try:
        if not workflow_prompt:
            return build_error_response(
                error="No workflow prompt provided",
                error_code="MISSING_WORKFLOW_PROMPT",
                message="workflow_prompt is required to guide the container workflow",
                recovery_options=[
                    "Provide a clear description of the container workflow to execute",
                    "Include specific goals and available tools",
                ],
                urgency="medium",
            )

        if not available_tools:
            return build_error_response(
                error="No tools specified",
                error_code="EMPTY_TOOLS_LIST",
                message="available_tools list cannot be empty",
                recovery_options=[
                    "Specify which container tools the LLM can use",
                    "Include at least one container tool for the workflow",
                ],
                urgency="medium",
            )

        logger.info("Starting agentic container workflow: %s...", workflow_prompt[:50])

        system = (
            "You are docker-mcp orchestrating Docker tools. "
            f"Available tool names: {', '.join(available_tools)}. "
            "Respond with a concise plan and which tools to call."
        )
        user_msg = f"Workflow (max {max_iterations} steps): {workflow_prompt}"
        reason = "The MCP client offers no sampling"

        if context is not None and hasattr(context, "sample"):
            try:
                reply = await context.sample(user_msg, system_prompt=system)
                text = getattr(reply, "text", None) or str(reply)
                return build_success_response(
                    operation="agentic_container_workflow",
                    summary="Plan written; no tool was run",
                    result={
                        "final_output": text,
                        "iterations": 1,
                        "executed_tools": [],
                        "sampling_used": True,
                    },
                    next_steps=["Call the tools named in the plan"],
                    sampling_used=True,
                )
            except Exception as sample_exc:
                logger.warning("Sampling failed: %s", sample_exc)
                reason = str(sample_exc)

        return build_error_response(
            error=f"No LLM available: {reason}",
            error_code="SAMPLING_UNAVAILABLE",
            message="No plan was made and no tool was run",
            recovery_options=[
                "Start Ollama or LM Studio, or set DOCKER_MCP_SAMPLING_BASE_URL and DOCKER_MCP_SAMPLING_MODEL",
                "Use an MCP client that supports sampling",
                "Use agentic_workflow, which needs no LLM",
            ],
        )
    except Exception as e:
        logger.error(f"Agentic container workflow failed: {e}", exc_info=True)
        return build_error_response(
            error="Agentic container workflow execution failed",
            error_code="WORKFLOW_EXECUTION_ERROR",
            message=f"An unexpected error occurred during the container workflow: {e!s}",
            recovery_options=[
                "Check the workflow_prompt for clarity and valid container instructions",
                "Ensure all container tools in available_tools are correctly implemented and registered",
                "Review Docker daemon status and resource availability",
                "Check container logs for detailed error messages",
            ],
            diagnostic_info={"exception": str(e), "workflow_type": "container_orchestration"},
            urgency="high",
        )
