"""
brain/response_generator.py
============================
Dynamic, contextual TTS response generation.

Replaces all hardcoded Fast_DF_TTS.speak('...') literals and the
Data/dlg_data.py string lists with LLM-generated natural responses.

The generator asks the LLM to produce a short, spoken-style sentence
based on:
  - What just happened (tool name, result, success/failure)
  - Conversation history
  - Time of day
  - User name (from preferences)

Offline / no-LLM fallback
--------------------------
When no LLM is reachable (or for startup announcements), a small
template-based fallback is used so the assistant always has something
to say.

Public API
----------
    generate_response(context) -> str
    speak_response(context)            # generates + speaks via Fast_DF_TTS
    speak_startup(online: bool)        # replaces online_dlg / offline_dlg
    speak_error(apology: str)
"""

import datetime
import logging
import os
import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Offline fallback templates
# ---------------------------------------------------------------------------

_ONLINE_TEMPLATES = [
    "Sir, I am online and ready for your commands.",
    "Good {tod}, Sir. Optimus is online and at your service.",
    "All systems are online. How can I help you today, Sir?",
    "I'm online and fully operational, Sir.",
    "Optimus is ready. What would you like to do, Sir?",
    "Systems are up, Sir. Ready when you are.",
    "Good {tod}. I'm online and listening, Sir.",
]

_OFFLINE_TEMPLATES = [
    "Sir, I am offline. Please connect to the internet.",
    "No network detected, Sir. My cloud features are unavailable.",
    "I'm offline, Sir. Please check your Wi-Fi connection.",
    "Sir, I cannot reach the internet. Some features will be limited.",
    "Offline mode active, Sir. Basic commands are still available.",
]

_SUCCESS_TEMPLATES: Dict[str, List[str]] = {
    "open_app":       ["Opened {app_name}, Sir.", "Sure, {app_name} is now open."],
    "open_website":   ["Opening {url_or_query} now.", "Sure, launching {url_or_query}."],
    "close_app":      ["Closed {target}, Sir.", "Done, {target} has been closed."],
    "play_music":     ["Playing {track} on {platform}, Sir.", "Sure, here's {track}."],
    "pause_music":    ["Music paused, Sir.", "Paused."],
    "resume_music":   ["Resuming playback, Sir.", "Music resumed."],
    "next_track":     ["Skipping to the next track, Sir.", "Next song."],
    "volume_control": ["Volume {direction}, Sir.", "Done."],
    "get_time":       ["{output}"],
    "get_date":       ["{output}"],
    "get_weather":    ["{output}"],
    "browser_action": ["Done, Sir.", "Browser action completed."],
    "recycle_bin":    ["Done, Sir.", "Recycle Bin action completed."],
    "write_code":     ["{output}"],
    "general_qa":     ["{output}"],
    "default":        ["Done, Sir.", "Completed.", "Sure, done."],
}

_FAILURE_TEMPLATES = [
    "I'm sorry, Sir. {apology}",
    "Apologies, Sir. {apology}",
    "Sir, I ran into a problem. {apology}",
]


def _time_of_day() -> str:
    hour = datetime.datetime.now().hour
    if 5 <= hour < 12:
        return "morning"
    elif 12 <= hour < 17:
        return "afternoon"
    elif 17 <= hour < 21:
        return "evening"
    return "night"


def _offline_fallback_response(
    tool_name: str,
    args: dict,
    output: Any,
    success: bool,
    apology: str = "",
) -> str:
    """Generate a response using templates when LLM is unavailable."""
    if not success:
        template = random.choice(_FAILURE_TEMPLATES)
        return template.format(apology=apology or "I couldn't complete that.")

    templates = _SUCCESS_TEMPLATES.get(tool_name, _SUCCESS_TEMPLATES["default"])
    template = random.choice(templates)

    # Build a safe substitution dict from args + output
    subs: Dict[str, str] = {k: str(v) for k, v in args.items() if v is not None}
    subs["output"] = str(output) if output else ""
    subs["tod"] = _time_of_day()

    try:
        return template.format(**subs)
    except KeyError:
        return random.choice(_SUCCESS_TEMPLATES["default"])


# ---------------------------------------------------------------------------
# Context dataclass
# ---------------------------------------------------------------------------

@dataclass
class ResponseContext:
    """All the information the response generator needs."""
    tool_name: str = ""
    args: dict = field(default_factory=dict)
    output: Any = None
    success: bool = True
    apology: str = ""
    utterance: str = ""                    # Original user utterance
    history: List[Dict] = field(default_factory=list)
    user_name: str = "Sir"
    is_conversational: bool = False        # True -> output IS the answer
    conversational_answer: str = ""


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

_RESPONSE_SYSTEM_PROMPT = """\
You are Optimus, a polished Windows personal voice assistant.
Generate a SHORT, natural, spoken response (1-2 sentences max) based on what just happened.

Rules:
- Address the user as "{user_name}".
- Time of day: {tod}.
- Be warm, concise, and human. No bullet points, no markdown.
- If the result already contains the full answer (e.g. weather, time), just speak it naturally.
- If it was a simple action (open app, volume), give a brief confirmation.
- Never say "I am an AI" or use asterisks.
- Start with "{user_name}," only if it sounds natural (not every sentence).

What just happened:
  Tool: {tool_name}
  Args: {args_summary}
  Success: {success}
  Result: {result_summary}
  Original request: "{utterance}"
"""


def generate_response(ctx: ResponseContext) -> str:
    """
    Generate a natural spoken response for the given context.
    Falls back to templates if LLM is unavailable.
    """
    # For purely conversational answers, the LLM already generated the text
    if ctx.is_conversational and ctx.conversational_answer:
        return ctx.conversational_answer

    # For tool results that are already full answers (weather, time, Q&A)
    if ctx.tool_name in ("get_time", "get_date", "get_weather", "general_qa"):
        if ctx.output:
            return str(ctx.output)

    # Try LLM-generated response
    try:
        from brain.llm_provider import llm_chat

        args_summary = ", ".join(
            f"{k}={v}" for k, v in ctx.args.items() if v is not None
        )
        result_summary = (
            str(ctx.output)[:200] if ctx.output else (ctx.apology or "no output")
        )

        system_prompt = _RESPONSE_SYSTEM_PROMPT.format(
            user_name=ctx.user_name,
            tod=_time_of_day(),
            tool_name=ctx.tool_name or "unknown",
            args_summary=args_summary or "none",
            success=ctx.success,
            result_summary=result_summary,
            utterance=ctx.utterance[:100],
        )

        messages = [{"role": "user", "content": system_prompt}]
        response = llm_chat(messages, temperature=0.7, max_tokens=120)
        # Strip any accidental markdown
        response = response.replace("*", "").replace("`", "").strip()
        return response

    except Exception as exc:
        logger.warning(
            "LLM response generation failed: %s. Using template.", exc
        )
        return _offline_fallback_response(
            tool_name=ctx.tool_name,
            args=ctx.args,
            output=ctx.output,
            success=ctx.success,
            apology=ctx.apology,
        )


def speak_response(ctx: ResponseContext) -> None:
    """Generate a response and speak it via Fast_DF_TTS.speak_stream."""
    from TextToSpeech.Fast_DF_TTS import speak_stream, speak

    text = generate_response(ctx)
    if not text:
        return

    # Split into sentences for streaming
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", text)
        if s.strip()
    ]
    if sentences:
        speak_stream(sentences)
    else:
        speak(text)


def speak_startup(online: bool, user_name: str = "Sir") -> None:
    """
    Speak the startup announcement (replaces online_dlg / offline_dlg).
    Uses LLM if available, otherwise falls back to templates.
    """
    from TextToSpeech.Fast_DF_TTS import speak

    tod = _time_of_day()

    if online:
        try:
            from brain.llm_provider import llm_chat
            prompt = (
                f"Generate a single short startup greeting for Optimus, "
                f"a Windows voice assistant. "
                f"Address the user as '{user_name}'. Time of day: {tod}. "
                f"Confirm you are online and ready. Max 15 words. No markdown."
            )
            msg = llm_chat(
                [{"role": "user", "content": prompt}],
                temperature=0.9,
                max_tokens=40,
            )
            speak(msg.strip().replace("*", ""))
            return
        except Exception:
            pass
        template = random.choice(_ONLINE_TEMPLATES)
        speak(template.format(tod=tod, user_name=user_name))
    else:
        template = random.choice(_OFFLINE_TEMPLATES)
        speak(template.format(user_name=user_name))


def speak_error(apology: str, user_name: str = "Sir") -> None:
    """Speak a contextual error/apology message."""
    from TextToSpeech.Fast_DF_TTS import speak
    template = random.choice(_FAILURE_TEMPLATES)
    speak(template.format(apology=apology, user_name=user_name))
