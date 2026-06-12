"""
brain/orchestrator.py
=====================
Top-level entry point for the neural agentic brain.

process_command(utterance) is the single function called by co_brain.py
instead of Auto_main_brain(). It:

1. Records the utterance in memory.
2. Fetches conversation history + user preferences.
3. Routes the utterance through the IntentRouter.
4. Executes each tool call via the Supervisor (with self-healing).
5. Generates a natural spoken response via the ResponseGenerator.
6. Speaks the response via Fast_DF_TTS.
7. Records the assistant response in memory.

For purely conversational answers (no tool call), the LLM-generated
answer is spoken directly.
"""

import logging
import os
import re

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tools that handle their own TTS internally — we skip speaking for these
# unless they return a non-trivial string result.
# ---------------------------------------------------------------------------
_SELF_SPEAKING_TOOLS = frozenset({
    "trip_planner",
    "transport_booking",
    "social_media",
    "youtube_action",
    "write_code",
    "recycle_bin",
    "play_music",
    "pause_music",
    "resume_music",
    "next_track",
    "close_app",
    "window_state",
    "browser_action",
    "search",
    "open_app",
    "open_website",
    "send_email",
})

_TRIVIAL_OUTPUTS = {"ok", "none", "", "true", "false"}


def process_command(utterance: str) -> None:
    """
    Full neural pipeline: utterance -> intent -> tool execution -> spoken response.

    Parameters
    ----------
    utterance : str
        The raw voice command after wake-word stripping.
    """
    if not utterance or not utterance.strip():
        logger.debug("Empty utterance received; ignoring.")
        return

    utterance = utterance.strip()
    logger.info("Processing command: '%s'", utterance)

    # ------------------------------------------------------------------
    # 1. Memory: record user utterance, fetch context
    # ------------------------------------------------------------------
    from brain.memory import get_memory
    memory = get_memory()
    memory.record_user_command(utterance)

    ctx_data = memory.get_context_for_llm(max_turns=10)
    history = ctx_data.get("history", [])
    preferences = ctx_data.get("preferences", {})
    user_name = str(preferences.get("user_name", "Sir"))

    # ------------------------------------------------------------------
    # 2. Intent routing
    # ------------------------------------------------------------------
    from brain.intent_router import route_command
    router_result = route_command(utterance, history=history, preferences=preferences)

    # ------------------------------------------------------------------
    # 3. Handle conversational (no-tool) responses
    # ------------------------------------------------------------------
    if router_result.is_conversational:
        answer = router_result.conversational_answer or ""
        if not answer:
            # Router returned conversational but no answer — ask LLM directly
            from brain.llm_provider import llm_chat
            try:
                answer = llm_chat(
                    [{"role": "user", "content": utterance}],
                    temperature=0.5,
                    max_tokens=256,
                )
            except Exception as exc:
                logger.error("Conversational LLM call failed: %s", exc)
                answer = "I'm sorry, I couldn't process that right now."

        _speak_text(answer)
        memory.record_assistant_response(answer)
        return

    # ------------------------------------------------------------------
    # 4. Tool execution with self-healing
    # ------------------------------------------------------------------
    from brain.self_healing import supervised_execute_many
    from brain.response_generator import ResponseContext, speak_response

    results = supervised_execute_many(router_result.tool_calls)

    # ------------------------------------------------------------------
    # 5. Generate and speak response for each result
    # ------------------------------------------------------------------
    for result in results:
        output = result.output
        output_str = str(output).strip().lower() if output is not None else ""

        if result.success and result.tool_name in _SELF_SPEAKING_TOOLS:
            # These tools speak themselves; only speak if there's an
            # explicit non-trivial string output
            if output and output_str not in _TRIVIAL_OUTPUTS:
                _speak_text(str(output))
            # Record success silently
            if output:
                memory.record_assistant_response(str(output)[:300])
            continue

        # For tools that don't speak themselves, generate a natural response
        ctx = ResponseContext(
            tool_name=result.tool_name,
            args=result.args,
            output=output,
            success=result.success,
            apology=result.apology,
            utterance=utterance,
            history=history,
            user_name=user_name,
        )
        speak_response(ctx)

        if result.success and output:
            memory.record_assistant_response(str(output)[:300])
        elif not result.success:
            memory.record_assistant_response(result.apology or "Error occurred.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _speak_text(text: str) -> None:
    """Speak *text* via Fast_DF_TTS.speak_stream, splitting into sentences."""
    from TextToSpeech.Fast_DF_TTS import speak_stream, speak

    if not text:
        return
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", text)
        if s.strip()
    ]
    if sentences:
        speak_stream(sentences)
    else:
        speak(text)
