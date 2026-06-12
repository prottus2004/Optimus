"""
brain/intent_router.py
======================
LLM-based intent parser that maps rough, conversational human utterances
to one or more tool calls with extracted, typed arguments.

Flow
----
1. Build a system prompt that lists all registered tools with their schemas.
2. Inject recent conversation history and user preferences from memory.
3. Ask the LLM to return a JSON object describing tool calls or a conversational
   answer when no automation intent matches.
4. Parse and validate the response; fall back to general_qa on any error.

The router supports multi-step commands in a single utterance:
    "open spotify and play Shape of You" -> [open_app, play_music]

Environment variables
---------------------
    INTENT_ROUTER_MAX_TOKENS  (default: 512)
    INTENT_ROUTER_TEMPERATURE (default: 0.1)
"""

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.llm_provider import llm_chat_json, llm_chat
from brain.tool_registry import get_registry, ToolCall  # ToolCall lives in tool_registry

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class RouterResult:
    """Result returned by the intent router."""
    tool_calls: List[ToolCall] = field(default_factory=list)
    is_conversational: bool = False    # True -> no automation, just Q&A
    conversational_answer: str = ""    # Pre-generated answer (optional)
    raw_utterance: str = ""


# ---------------------------------------------------------------------------
# System prompt builder
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT_TEMPLATE = """\
You are the intent-parsing engine for Optimus, a Windows personal voice assistant.
Your ONLY job is to parse the user's utterance and return a JSON response.

## Available Tools
{tools_json}

## Instructions
1. Analyse the user's utterance carefully, including implied meaning.
   Examples of implied intent:
   - "it's too loud in here"  -> volume_control(direction="down")
   - "I'm bored, put something on" -> play_music(track="random", platform="spotify")
   - "what time is it?" -> get_time()
   - "open youtube and search for lo-fi music" -> [open_website(url_or_query="youtube.com"), search(query="lo-fi music")]
   - "close chrome" -> close_app(target="chrome")
   - "make the window bigger" -> window_state(action="maximize")

2. If the utterance maps to one or more automation tools, return:
{{
  "type": "tool_calls",
  "calls": [
    {{"tool": "<tool_name>", "args": {{...}}}},
    ...
  ]
}}

3. If the utterance is purely conversational (no automation intent), return:
{{
  "type": "conversational",
  "answer": "<short, natural spoken response>"
}}

4. RULES:
   - Return ONLY valid JSON. No markdown, no explanation outside the JSON.
   - For multi-step commands, include ALL steps in the "calls" array in order.
   - If a required argument cannot be inferred, use a sensible default or omit it.
   - Prefer specific tools over general_qa whenever possible.
   - For play_music with no specific song, use track="random".
   - Never invent tool names not in the list above.
   - For volume: "too loud" -> direction="down", "can't hear" -> direction="up".
   - For window_state: action must be exactly "maximize" or "minimize".

## User Context
{context}
"""


# ---------------------------------------------------------------------------
# Intent Router
# ---------------------------------------------------------------------------

class IntentRouter:
    """
    Converts a raw voice command string into one or more ToolCall objects.
    """

    def __init__(self):
        self._registry = get_registry()

    def _build_system_prompt(self, context: str = "") -> str:
        tools = self._registry.schema_for_prompt()
        tools_json = json.dumps(tools, indent=2)
        return _SYSTEM_PROMPT_TEMPLATE.format(
            tools_json=tools_json,
            context=context or "No additional context.",
        )

    def _build_context_string(
        self,
        history: Optional[List[Dict]] = None,
        preferences: Optional[Dict] = None,
    ) -> str:
        parts = []
        if preferences:
            # Only include non-internal preference keys (skip cmd_freq:* etc.)
            display_prefs = {
                k: v for k, v in preferences.items()
                if not k.startswith("cmd_freq:") and not k.startswith("fav_")
            }
            if display_prefs:
                prefs_str = ", ".join(
                    f"{k}: {v}" for k, v in list(display_prefs.items())[:5]
                )
                parts.append(f"User preferences: {prefs_str}")

            # Summarise favourite apps/sites for context
            fav_apps = [
                k.replace("fav_app:", "") for k, v in preferences.items()
                if k.startswith("fav_app:") and isinstance(v, int) and v > 1
            ]
            if fav_apps:
                parts.append(f"Frequently used apps: {', '.join(fav_apps[:5])}")

        if history:
            recent = history[-4:]  # last 4 turns
            turns = [
                f"  {turn.get('role', 'user')}: {turn.get('content', '')}"
                for turn in recent
            ]
            parts.append("Recent conversation:\n" + "\n".join(turns))

        return "\n".join(parts) if parts else ""

    def _parse_llm_response(self, raw: Any, utterance: str) -> RouterResult:
        """Parse the LLM JSON response into a RouterResult."""
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                logger.warning("LLM returned non-JSON string; falling back to general_qa.")
                return self._fallback_result(utterance)

        response_type = raw.get("type", "")

        if response_type == "conversational":
            return RouterResult(
                is_conversational=True,
                conversational_answer=raw.get("answer", ""),
                raw_utterance=utterance,
            )

        if response_type == "tool_calls":
            calls_raw = raw.get("calls", [])
            tool_calls = []
            for call in calls_raw:
                tool_name = call.get("tool", "")
                args = call.get("args", {})
                if not self._registry.get(tool_name):
                    logger.warning(
                        "LLM returned unknown tool '%s'; skipping.", tool_name
                    )
                    continue
                tool_calls.append(ToolCall(
                    tool_name=tool_name,
                    args=args if isinstance(args, dict) else {},
                    raw_intent=utterance,
                ))
            if not tool_calls:
                return self._fallback_result(utterance)
            return RouterResult(tool_calls=tool_calls, raw_utterance=utterance)

        logger.warning("Unexpected LLM response type '%s'; falling back.", response_type)
        return self._fallback_result(utterance)

    def _fallback_result(self, utterance: str) -> RouterResult:
        """Return a general_qa fallback when routing fails."""
        return RouterResult(
            tool_calls=[ToolCall(
                tool_name="general_qa",
                args={"question": utterance},
                raw_intent=utterance,
            )],
            raw_utterance=utterance,
        )

    def route(
        self,
        utterance: str,
        history: Optional[List[Dict]] = None,
        preferences: Optional[Dict] = None,
    ) -> RouterResult:
        """
        Parse *utterance* and return a RouterResult with tool calls or a
        conversational answer.

        Parameters
        ----------
        utterance    : The raw voice command (post wake-word stripping).
        history      : Recent conversation turns [{"role": ..., "content": ...}].
        preferences  : User preference dict from memory module.
        """
        if not utterance.strip():
            return RouterResult(
                is_conversational=True,
                conversational_answer="I didn't catch that. Could you repeat?",
                raw_utterance=utterance,
            )

        context = self._build_context_string(history, preferences)
        system_prompt = self._build_system_prompt(context)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": utterance},
        ]

        max_tokens = int(os.getenv("INTENT_ROUTER_MAX_TOKENS", "512"))
        temperature = float(os.getenv("INTENT_ROUTER_TEMPERATURE", "0.1"))

        try:
            raw_response = llm_chat_json(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            result = self._parse_llm_response(raw_response, utterance)
            logger.info(
                "Routed '%s' -> %s",
                utterance[:60],
                [tc.tool_name for tc in result.tool_calls]
                if not result.is_conversational
                else "conversational",
            )
            return result

        except Exception as exc:
            logger.error(
                "Intent routing failed: %s. Falling back to general_qa.", exc
            )
            return self._fallback_result(utterance)


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_router: Optional[IntentRouter] = None


def get_router() -> IntentRouter:
    global _router
    if _router is None:
        _router = IntentRouter()
    return _router


def route_command(
    utterance: str,
    history: Optional[List[Dict]] = None,
    preferences: Optional[Dict] = None,
) -> RouterResult:
    """Convenience wrapper around the global IntentRouter."""
    return get_router().route(utterance, history=history, preferences=preferences)
