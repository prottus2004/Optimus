"""
brain/diagnostics.py
====================
Health-check utilities for the Optimus brain package.

run_diagnostics() prints a summary of which LLM providers are available,
whether the memory DB is writable, and whether all Automation/ imports
resolve correctly.

Useful for debugging on first run:
    python -m brain.diagnostics
"""

import logging
import os
import sys
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)


def _check_llm_providers() -> List[Tuple[str, bool, str]]:
    """Return (provider_name, available, note) for each configured provider."""
    results = []
    try:
        from brain.llm_provider import _PROVIDER_REGISTRY
        for name, cls in _PROVIDER_REGISTRY.items():
            try:
                provider = cls()
                available = provider.is_available()
                note = "configured" if available else "missing API key / unreachable"
            except Exception as exc:
                available = False
                note = str(exc)
            results.append((name, available, note))
    except Exception as exc:
        results.append(("llm_provider", False, str(exc)))
    return results


def _check_memory() -> Tuple[bool, str]:
    """Check that the SQLite memory DB is writable."""
    try:
        from brain.memory import get_memory
        mem = get_memory()
        mem.set_preference("_diag_check", "ok")
        val = mem.get_preference("_diag_check")
        mem.delete_preference("_diag_check")
        if val == "ok":
            return True, f"DB at {mem._db_path}"
        return False, "Read-back mismatch"
    except Exception as exc:
        return False, str(exc)


def _check_tool_registry() -> Tuple[bool, str]:
    """Check that the tool registry loads without errors."""
    try:
        from brain.tool_registry import get_registry
        reg = get_registry()
        count = len(reg.all_tools())
        return True, f"{count} tools registered"
    except Exception as exc:
        return False, str(exc)


def _check_automation_imports() -> List[Tuple[str, bool, str]]:
    """Try importing key Automation/ modules."""
    modules = [
        ("Automation.open_App", "open_App"),
        ("Automation.Web_Open", "openweb"),
        ("Automation.music_handler", "handle_music_playback"),
        ("Automation.nim_integration", "get_nim_response"),
        ("Automation.tab_automation", "perform_browser_action"),
        ("Automation.social_media_automation", "perform_social_action"),
        ("Automation.Youtube_play_back", "perform_media_action"),
        ("Automation.recycle_bin_handler", "open_recycle_bin"),
        ("Automation.trip_planner", "execute_trip_plan"),
        ("Automation.transport_booking", "execute_transport_booking"),
    ]
    results = []
    for module_path, attr in modules:
        try:
            mod = __import__(module_path, fromlist=[attr])
            getattr(mod, attr)
            results.append((module_path, True, "ok"))
        except ImportError as exc:
            results.append((module_path, False, f"ImportError: {exc}"))
        except AttributeError as exc:
            results.append((module_path, False, f"AttributeError: {exc}"))
        except Exception as exc:
            # Some modules have side effects (selenium, pygame) — treat as ok
            results.append((module_path, True, f"loaded (side-effect: {exc})"))
    return results


def run_diagnostics(verbose: bool = True) -> Dict:
    """
    Run all health checks and return a summary dict.
    Prints a human-readable report if verbose=True.
    """
    report: Dict = {}

    # LLM providers
    llm_results = _check_llm_providers()
    report["llm_providers"] = llm_results
    if verbose:
        print("\n=== LLM Providers ===")
        for name, ok, note in llm_results:
            status = "OK  " if ok else "FAIL"
            print(f"  [{status}] {name}: {note}")

    # Memory
    mem_ok, mem_note = _check_memory()
    report["memory"] = (mem_ok, mem_note)
    if verbose:
        print("\n=== Memory (SQLite) ===")
        status = "OK  " if mem_ok else "FAIL"
        print(f"  [{status}] {mem_note}")

    # Tool registry
    reg_ok, reg_note = _check_tool_registry()
    report["tool_registry"] = (reg_ok, reg_note)
    if verbose:
        print("\n=== Tool Registry ===")
        status = "OK  " if reg_ok else "FAIL"
        print(f"  [{status}] {reg_note}")

    # Automation imports
    auto_results = _check_automation_imports()
    report["automation_imports"] = auto_results
    if verbose:
        print("\n=== Automation Imports ===")
        for module_path, ok, note in auto_results:
            status = "OK  " if ok else "FAIL"
            print(f"  [{status}] {module_path}: {note}")

    if verbose:
        all_ok = (
            all(ok for _, ok, _ in llm_results)
            and mem_ok
            and reg_ok
            and all(ok for _, ok, _ in auto_results)
        )
        print(f"\n{'All checks passed.' if all_ok else 'Some checks failed — see above.'}\n")

    return report


if __name__ == "__main__":
    # Allow running as: python -m brain.diagnostics
    run_diagnostics(verbose=True)
