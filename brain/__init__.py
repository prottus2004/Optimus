"""
brain/ — Neural, LLM-driven agentic core for Optimus AI Assistant.

Modules
-------
llm_provider      : Pluggable LLM provider chain (NIM → Groq → Gemini → Ollama).
tool_registry     : Typed tool wrappers around every Automation/ capability.
intent_router     : LLM-based intent parser that maps utterances to tool calls.
memory            : SQLite-backed conversation history and user-preference store.
self_healing      : Supervisor that retries failed tool calls with LLM guidance.
response_generator: Dynamic, contextual TTS response generation.
orchestrator      : Top-level entry point wiring all modules together.
"""

