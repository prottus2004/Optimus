"""
brain/self_healing.py
=====================
Supervisor that wraps every tool execution with:

1. Structured logging to the SQLite memory store.
2. On failure: feeds the error back to the LLM to analyse and suggest a
   corrected tool call or an alternative tool (max MAX_RETRIES attempts).
3. After exhausting retries: returns a contextual apology string so the
   response generator can speak it naturally.

Environment variables
---------------------
    SELF_HEALING_MAX_RETRIES  (default: 2)
    SELF_HEALING_TIMEOUT      (default: 30 seconds per attempt)
"""

import logging
import os
import time
import traceback
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.llm_provider import llm_chat_json
from brain.memory import get_memory
from brain.tool_registry import get_registry, ToolCall  # ToolCall lives in tool_registry

logger = logging.getLogger(__name__)

MAX_RETRIES = int(os.getenv("SELF_HEALING_MAX_RETRIES", "2"))


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ExecutionResult:
    """Result of a supervised tool execution."""
    tool_name: str
    args: dict
    success: bool
    output: Any = None
    error: str = ""
    retries: int = 0
    duration_ms: int = 0
    apology: str = ""  # Set when all retries are exhausted


# ---------------------------------------------------------------------------
# LLM-guided error analysis
# ---------------------------------------------------------------------------

_HEAL_SYSTEM_PROMPT = """\
You are the self-healing engine for Optimus, a Windows voice assistant.
A tool call just failed. Your job is to suggest a corrected retry.

Available tools (names only):
{tool_names}

The failed call was:
  tool: {tool_name}
  args: {args_json}
  error: {error}

Respond with ONLY valid JSON in one of these two forms:

1. Retry with corrected args (same or different tool):
{{
  "action": "retry",
  "tool": "<tool_name>",
  "args": {{...}}
}}

2. Give up (error is unrecoverable):
{{
  "action": "give_up",
  "reason": "<brief human-readable explanation for the user>"
}}
"""


def _ask_llm_for_fix(tool_name: str, args: dict, error: str) -> dict:
    """
    Ask the LLM to analyse the failure and suggest a corrected call.
    Returns a dict with keys: action ("retry" | "give_up"), tool, args, reason.
    """
    import json
    registry = get_registry()
    tool_names = ", ".join(t.name for t in registry.all_tools())

    system_prompt = _HEAL_SYSTEM_PROMPT.format(
        tool_names=tool_names,
        tool_name=tool_name,
        args_json=json.dumps(args, default=str),
        error=error[:500],
    )

    messages = [{"role": "user", "content": system_prompt}]

    try:
        result = llm_chat_json(messages, temperature=0.1, max_tokens=256)
        return result if isinstance(result, dict) else {}
    except Exception as exc:
        logger.warning("Self-healing LLM call failed: %s", exc)
        return {"action": "give_up", "reason": "I ran into an unexpected error."}


# ---------------------------------------------------------------------------
# Supervisor
# ---------------------------------------------------------------------------

class Supervisor:
    """
    Executes a ToolCall with retry logic and structured logging.
    """

    def __init__(self):
        self._registry = get_registry()
        self._memory = get_memory()

    def execute(self, tool_call: ToolCall) -> ExecutionResult:
        """
        Execute *tool_call* with up to MAX_RETRIES self-healing retries.
        Always logs to memory.
        """
        tool_name = tool_call.tool_name
        args = dict(tool_call.args)
        retries = 0
        last_error = ""

        while retries <= MAX_RETRIES:
            start = time.time()
            try:
                output = self._registry.execute(tool_name, args)
                duration_ms = int((time.time() - start) * 1000)

                # Success
                self._memory.log_task(
                    tool=tool_name,
                    args=args,
                    outcome=str(output)[:500] if output else "ok",
                    duration_ms=duration_ms,
                    retries=retries,
                )
                self._memory.learn_from_tool_success(tool_name, args)

                return ExecutionResult(
                    tool_name=tool_name,
                    args=args,
                    success=True,
                    output=output,
                    retries=retries,
                    duration_ms=duration_ms,
                )

            except Exception as exc:
                duration_ms = int((time.time() - start) * 1000)
                last_error = (
                    f"{type(exc).__name__}: {exc}\n"
                    f"{traceback.format_exc()[-800:]}"
                )
                logger.warning(
                    "Tool '%s' failed (attempt %d/%d): %s",
                    tool_name, retries + 1, MAX_RETRIES + 1, exc,
                )

                if retries < MAX_RETRIES:
                    # Ask LLM for a fix
                    fix = _ask_llm_for_fix(tool_name, args, last_error)
                    action = fix.get("action", "give_up")

                    if action == "retry":
                        new_tool = fix.get("tool", tool_name)
                        new_args = fix.get("args", args)
                        logger.info(
                            "Self-healing: retrying as tool='%s' args=%s",
                            new_tool, new_args,
                        )
                        tool_name = new_tool
                        args = new_args if isinstance(new_args, dict) else args
                    else:
                        # LLM says give up
                        reason = fix.get(
                            "reason", "I encountered an unrecoverable error."
                        )
                        self._memory.log_task(
                            tool=tool_name,
                            args=args,
                            error=last_error[:500],
                            duration_ms=duration_ms,
                            retries=retries,
                        )
                        return ExecutionResult(
                            tool_name=tool_name,
                            args=args,
                            success=False,
                            error=last_error,
                            retries=retries,
                            duration_ms=duration_ms,
                            apology=reason,
                        )

                retries += 1

        # All retries exhausted
        self._memory.log_task(
            tool=tool_name,
            args=args,
            error=last_error[:500],
            duration_ms=0,
            retries=retries,
        )
        apology = (
            f"I tried {retries} times but couldn't complete that. "
            "Please check if the application is installed or try again."
        )
        return ExecutionResult(
            tool_name=tool_name,
            args=args,
            success=False,
            error=last_error,
            retries=retries,
            apology=apology,
        )

    def execute_many(self, tool_calls: List[ToolCall]) -> List[ExecutionResult]:
        """Execute a list of tool calls sequentially, stopping on critical failure."""
        results = []
        for tc in tool_calls:
            result = self.execute(tc)
            results.append(result)
            if not result.success:
                logger.warning(
                    "Stopping multi-step execution after failure in '%s'.",
                    tc.tool_name,
                )
                break
        return results


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_supervisor: Optional[Supervisor] = None


def get_supervisor() -> Supervisor:
    global _supervisor
    if _supervisor is None:
        _supervisor = Supervisor()
    return _supervisor


def supervised_execute(tool_call: ToolCall) -> ExecutionResult:
    """Convenience wrapper."""
    return get_supervisor().execute(tool_call)


def supervised_execute_many(tool_calls: List[ToolCall]) -> List[ExecutionResult]:
    """Convenience wrapper for multi-step execution."""
    return get_supervisor().execute_many(tool_calls)
