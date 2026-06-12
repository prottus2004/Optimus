"""
brain/tool_registry.py
======================
Typed tool wrappers around every Automation/ capability.

Each tool is a dataclass with:
    name        : unique snake_case identifier
    description : natural-language description used in the LLM prompt
    parameters  : Pydantic model describing the arguments
    execute()   : calls the underlying Automation/ function

The ToolRegistry collects all tools and exposes:
    registry.get(name)           -> Tool
    registry.schema_for_prompt() -> JSON-serialisable list for the LLM
    registry.execute(name, args) -> Any

ToolCall is also defined here (not in intent_router) to avoid circular imports.
"""

import datetime
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Type

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# ToolCall — defined here so self_healing and intent_router can both import it
# ---------------------------------------------------------------------------

@dataclass
class ToolCall:
    """A single resolved tool call with its arguments."""
    tool_name: str
    args: Dict[str, Any] = field(default_factory=dict)
    raw_intent: str = ""  # The original utterance fragment


# ---------------------------------------------------------------------------
# Base classes
# ---------------------------------------------------------------------------

class ToolParams(BaseModel):
    """Base class for all tool parameter models."""
    pass


@dataclass
class Tool:
    name: str
    description: str
    params_model: Type[ToolParams]
    _fn: Callable[..., Any] = field(repr=False)

    def execute(self, **kwargs) -> Any:
        params = self.params_model(**kwargs)
        return self._fn(**params.model_dump())

    def schema(self) -> dict:
        """Return a JSON-serialisable schema for the LLM prompt."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.params_model.model_json_schema(),
        }


# ---------------------------------------------------------------------------
# Parameter models
# ---------------------------------------------------------------------------

class OpenAppParams(ToolParams):
    app_name: str = Field(..., description="Name of the application to open (e.g. 'chrome', 'notepad', 'spotify')")


class OpenWebParams(ToolParams):
    url_or_query: str = Field(..., description="URL or website name to open in the browser")
    browser: Optional[str] = Field(None, description="Preferred browser: 'chrome', 'edge', 'brave', or None for default")


class CloseAppParams(ToolParams):
    target: str = Field(..., description="App name, window title, or website/tab keyword to close. Use 'current' to close the active window.")


class WindowStateParams(ToolParams):
    action: str = Field(..., description="'maximize' or 'minimize'")
    target: Optional[str] = Field(None, description="App or window name. Leave empty for the active window.")


class PlayMusicParams(ToolParams):
    track: str = Field(..., description="Song or track name to play")
    artist: Optional[str] = Field(None, description="Artist name (optional)")
    movie: Optional[str] = Field(None, description="Movie/album name (optional)")
    platform: str = Field("spotify", description="'spotify' or 'youtube'")


class PauseMusicParams(ToolParams):
    pass


class ResumeMusicParams(ToolParams):
    pass


class NextTrackParams(ToolParams):
    pass


class VolumeParams(ToolParams):
    direction: str = Field(..., description="'up', 'down', or 'mute'")
    amount: float = Field(0.10, description="Fractional step (0.0-1.0), default 0.10")


class BrowserActionParams(ToolParams):
    action: str = Field(..., description=(
        "One of: new_tab, close_tab, close_window, next_tab, previous_tab, "
        "zoom_in, zoom_out, refresh, go_back, go_forward, full_screen, "
        "private_window, reopen_tab, new_window, address_bar, scroll_top, "
        "scroll_bottom, bookmark, bookmark_manager, history, bookmarks, "
        "downloads, dev_tools, page_source, clear_data, find_on_page, "
        "save_page, print_page, hard_refresh, stop_loading, browser_task_manager, "
        "switch_tab, reset_zoom"
    ))
    tab_number: Optional[int] = Field(None, description="Tab number (1-9) for switch_tab action")


class SearchParams(ToolParams):
    query: str = Field(..., description="Text to search for on the current page or browser")


class WeatherParams(ToolParams):
    location: str = Field(..., description="City or location name to get weather for")


class TimeParams(ToolParams):
    pass


class DateParams(ToolParams):
    pass


class SocialMediaParams(ToolParams):
    platform: str = Field(..., description="'instagram' or 'facebook'")
    action: str = Field(..., description="Full original command text for the social media action")


class YouTubeParams(ToolParams):
    action: str = Field(..., description="Full original command text for YouTube playback action")


class RecycleBinParams(ToolParams):
    action: str = Field(..., description=(
        "One of: open, empty, restore_all, find, delete_file, restore_file"
    ))
    filename: Optional[str] = Field(None, description="Filename for find/delete/restore actions")


class TripPlannerParams(ToolParams):
    command: str = Field(..., description="Full original trip planning command")


class TransportBookingParams(ToolParams):
    command: str = Field(..., description="Full original transport booking command")


class EmailParams(ToolParams):
    command: str = Field(..., description="Full original email command")


class CodeWriterParams(ToolParams):
    command: str = Field(..., description="Full original code writing request")


class GeneralQAParams(ToolParams):
    question: str = Field(..., description="The question or conversational input to answer")


# ---------------------------------------------------------------------------
# Tool implementation functions
# ---------------------------------------------------------------------------

def _open_app(app_name: str) -> str:
    from Automation.open_App import open_App
    open_App(app_name)
    return f"Opened {app_name}."


def _open_web(url_or_query: str, browser: Optional[str] = None) -> str:
    from Automation.Web_Open import openweb
    openweb(url_or_query)
    return f"Opened {url_or_query} in the browser."


def _close_app(target: str) -> str:
    """
    Delegates to Automation_Brain.close() which expects a full command string
    containing the word 'close' so it can strip it and extract the target.
    """
    from Automation.Automation_Brain import close
    # close() strips the word "close" from the command, so we must include it
    cmd = f"close {target}" if not target.lower().startswith("close") else target
    close(cmd)
    return f"Closed {target}."


def _window_state(action: str, target: Optional[str] = None) -> str:
    """
    Delegates to Automation_Brain.manage_window_state() which parses
    'maximize'/'minimize' from the command string.
    """
    from Automation.Automation_Brain import manage_window_state
    # manage_window_state() looks for 'maximize'/'minimize' in the command
    cmd = f"{action} {target}".strip() if target else action
    manage_window_state(cmd)
    return f"{action.capitalize()}d {target or 'active window'}."


def _play_music(track: str, artist: Optional[str] = None,
                movie: Optional[str] = None, platform: str = "spotify") -> str:
    from Automation.music_handler import handle_music_playback
    from Automation.Automation_Brain import clear_file

    parts = [f"play {track}"]
    if artist:
        parts.append(f"by {artist}")
    if movie:
        parts.append(f"from {movie}")
    if platform.lower() == "youtube":
        parts.append("on youtube")
    cmd = " ".join(parts)
    handle_music_playback(cmd, clear_file)
    return f"Playing {track} on {platform}."


def _pause_music() -> str:
    import pyautogui
    pyautogui.press("playpause")
    return "Music paused."


def _resume_music() -> str:
    import pyautogui
    import pygetwindow as gw
    try:
        wins = gw.getWindowsWithTitle("Spotify")
        if wins:
            w = wins[0]
            if w.isMinimized:
                w.restore()
                time.sleep(0.5)
            w.activate()
            time.sleep(0.3)
    except Exception:
        pass
    pyautogui.press("playpause")
    return "Music resumed."


def _next_track() -> str:
    import pyautogui
    pyautogui.press("nexttrack")
    return "Skipped to next track."


def _volume(direction: str, amount: float = 0.10) -> str:
    import pyautogui
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    direction = direction.lower()
    if direction == "mute":
        pyautogui.press("volumemute")
        return "Toggled mute."

    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    volume = cast(interface, POINTER(IAudioEndpointVolume))
    current = volume.GetMasterVolumeLevelScalar()

    if direction == "up":
        new_vol = min(1.0, current + amount)
        volume.SetMasterVolumeLevelScalar(new_vol, None)
        return f"Volume increased to {int(new_vol * 100)}%."
    elif direction == "down":
        new_vol = max(0.0, current - amount)
        volume.SetMasterVolumeLevelScalar(new_vol, None)
        return f"Volume decreased to {int(new_vol * 100)}%."
    return "Unknown volume direction."


def _browser_action(action: str, tab_number: Optional[int] = None) -> str:
    import pyautogui

    _MAP = {
        "new_tab":              lambda: pyautogui.hotkey("ctrl", "t"),
        "close_tab":            lambda: pyautogui.hotkey("ctrl", "w"),
        "close_window":         lambda: pyautogui.hotkey("ctrl", "shift", "w"),
        "next_tab":             lambda: pyautogui.hotkey("ctrl", "tab"),
        "previous_tab":         lambda: pyautogui.hotkey("ctrl", "shift", "tab"),
        "zoom_in":              lambda: pyautogui.hotkey("ctrl", "+"),
        "zoom_out":             lambda: pyautogui.hotkey("ctrl", "-"),
        "refresh":              lambda: pyautogui.hotkey("ctrl", "r"),
        "hard_refresh":         lambda: pyautogui.hotkey("ctrl", "shift", "r"),
        "go_back":              lambda: pyautogui.hotkey("alt", "left"),
        "go_forward":           lambda: pyautogui.hotkey("alt", "right"),
        "full_screen":          lambda: pyautogui.press("f11"),
        "private_window":       lambda: pyautogui.hotkey("ctrl", "shift", "n"),
        "reopen_tab":           lambda: pyautogui.hotkey("ctrl", "shift", "t"),
        "new_window":           lambda: pyautogui.hotkey("ctrl", "n"),
        "address_bar":          lambda: pyautogui.hotkey("ctrl", "l"),
        "scroll_top":           lambda: pyautogui.press("home"),
        "scroll_bottom":        lambda: pyautogui.press("end"),
        "bookmark":             lambda: pyautogui.hotkey("ctrl", "d"),
        "bookmark_manager":     lambda: pyautogui.hotkey("ctrl", "shift", "o"),
        "history":              lambda: pyautogui.hotkey("ctrl", "h"),
        "bookmarks":            lambda: pyautogui.hotkey("ctrl", "b"),
        "downloads":            lambda: pyautogui.hotkey("ctrl", "j"),
        "dev_tools":            lambda: pyautogui.press("f12"),
        "page_source":          lambda: pyautogui.hotkey("ctrl", "u"),
        "clear_data":           lambda: pyautogui.hotkey("ctrl", "shift", "delete"),
        "find_on_page":         lambda: pyautogui.hotkey("ctrl", "f"),
        "save_page":            lambda: pyautogui.hotkey("ctrl", "s"),
        "print_page":           lambda: pyautogui.hotkey("ctrl", "p"),
        "stop_loading":         lambda: pyautogui.press("esc"),
        "browser_task_manager": lambda: pyautogui.hotkey("shift", "esc"),
        "reset_zoom":           lambda: pyautogui.hotkey("ctrl", "0"),
    }

    if action == "switch_tab" and tab_number is not None:
        if 1 <= tab_number <= 8:
            pyautogui.hotkey("ctrl", str(tab_number))
        elif tab_number == 9:
            pyautogui.hotkey("ctrl", "9")
        return f"Switched to tab {tab_number}."

    fn = _MAP.get(action)
    if fn:
        fn()
        return f"Browser action '{action}' executed."
    return f"Unknown browser action: {action}."


def _search(query: str) -> str:
    import pyautogui
    pyautogui.press("/")
    time.sleep(0.3)
    pyautogui.write(query)
    time.sleep(0.3)
    pyautogui.press("enter")
    return f"Searched for '{query}'."


def _weather(location: str) -> str:
    from Automation.nim_integration import get_weather
    return get_weather(location)


def _get_time() -> str:
    now = datetime.datetime.now()
    return f"The current time is {now.strftime('%I:%M %p')}."


def _get_date() -> str:
    now = datetime.datetime.now()
    return f"Today is {now.strftime('%A, %B %d, %Y')}."


def _social_media(platform: str, action: str) -> str:
    from Automation.social_media_automation import perform_social_action
    perform_social_action(action)
    return f"Social media action on {platform} executed."


def _youtube(action: str) -> str:
    from Automation.Youtube_play_back import perform_media_action
    perform_media_action(action)
    return "YouTube action executed."


def _recycle_bin(action: str, filename: Optional[str] = None) -> str:
    from Automation.recycle_bin_handler import (
        open_recycle_bin, empty_recycle_bin_directly, restore_all_recycle_bin,
        find_item_in_bin, delete_specific_file_ui, restore_specific_file_ui,
    )
    if action == "open":
        open_recycle_bin()
        return "Opened Recycle Bin."
    elif action == "empty":
        empty_recycle_bin_directly()
        return "Recycle Bin emptied."
    elif action == "restore_all":
        restore_all_recycle_bin()
        return "All items restored from Recycle Bin."
    elif action == "find" and filename:
        find_item_in_bin(filename)
        return f"Searched for '{filename}' in Recycle Bin."
    elif action == "delete_file" and filename:
        delete_specific_file_ui(filename)
        return f"Permanently deleted '{filename}' from Recycle Bin."
    elif action == "restore_file" and filename:
        restore_specific_file_ui(filename)
        return f"Restored '{filename}' from Recycle Bin."
    return "Recycle Bin action completed."


def _trip_planner(command: str) -> str:
    from Automation.trip_planner import execute_trip_plan
    execute_trip_plan(command)
    return "Trip planning initiated."


def _transport_booking(command: str) -> str:
    from Automation.transport_booking import execute_transport_booking
    execute_transport_booking(command=command)
    return "Transport booking initiated."


def _email(command: str) -> str:
    try:
        from Automation.optimus_mailer import handle_email_command  # type: ignore
        handle_email_command(command)
    except (ImportError, AttributeError):
        logger.warning("optimus_mailer.handle_email_command not found; skipping.")
    return "Email action initiated."


def _code_writer(command: str) -> str:
    from Automation.Automation_Brain import write_code_to_ide_and_save
    from Automation.nim_integration import get_nim_rag_answer
    from TextToSpeech import Fast_DF_TTS
    Fast_DF_TTS.speak("Okay, let me prepare to write the code.")
    code = get_nim_rag_answer(command)
    if code and "sorry" not in code.lower():
        result = write_code_to_ide_and_save(code, command)
        return result
    return code or "Could not generate code."


def _general_qa(question: str) -> str:
    from Automation.nim_integration import get_nim_response
    return get_nim_response(question)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

class ToolRegistry:
    """Central registry of all available tools."""

    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._register_all()

    def _register(self, tool: Tool):
        self._tools[tool.name] = tool

    def _register_all(self):
        self._register(Tool(
            name="open_app",
            description=(
                "Open a desktop application by name "
                "(e.g. Chrome, Spotify, Notepad, VS Code, Discord, Calculator)."
            ),
            params_model=OpenAppParams,
            _fn=_open_app,
        ))
        self._register(Tool(
            name="open_website",
            description="Open a website or URL in the browser.",
            params_model=OpenWebParams,
            _fn=_open_web,
        ))
        self._register(Tool(
            name="close_app",
            description=(
                "Close an application, browser tab, or window by name. "
                "Use 'current' to close the active window."
            ),
            params_model=CloseAppParams,
            _fn=_close_app,
        ))
        self._register(Tool(
            name="window_state",
            description=(
                "Maximize or minimize a window. "
                "Specify the app name or leave empty for the active window."
            ),
            params_model=WindowStateParams,
            _fn=_window_state,
        ))
        self._register(Tool(
            name="play_music",
            description=(
                "Play a song or music. Supports Spotify (default) and YouTube. "
                "Understands natural requests like 'put something on', 'play some jazz', "
                "'play Shape of You by Ed Sheeran on YouTube'."
            ),
            params_model=PlayMusicParams,
            _fn=_play_music,
        ))
        self._register(Tool(
            name="pause_music",
            description="Pause the currently playing music or media.",
            params_model=PauseMusicParams,
            _fn=lambda: _pause_music(),
        ))
        self._register(Tool(
            name="resume_music",
            description="Resume paused music or media playback.",
            params_model=ResumeMusicParams,
            _fn=lambda: _resume_music(),
        ))
        self._register(Tool(
            name="next_track",
            description="Skip to the next song or track.",
            params_model=NextTrackParams,
            _fn=lambda: _next_track(),
        ))
        self._register(Tool(
            name="volume_control",
            description=(
                "Adjust system volume. Direction: 'up', 'down', or 'mute'. "
                "Understands natural language like 'it is too loud' -> down, "
                "'I cannot hear' -> up."
            ),
            params_model=VolumeParams,
            _fn=_volume,
        ))
        self._register(Tool(
            name="browser_action",
            description=(
                "Perform a browser keyboard shortcut action. Actions: new_tab, close_tab, "
                "close_window, next_tab, previous_tab, zoom_in, zoom_out, refresh, "
                "hard_refresh, go_back, go_forward, full_screen, private_window, "
                "reopen_tab, new_window, address_bar, scroll_top, scroll_bottom, "
                "bookmark, bookmark_manager, history, bookmarks, downloads, dev_tools, "
                "page_source, clear_data, find_on_page, save_page, print_page, "
                "stop_loading, browser_task_manager, switch_tab, reset_zoom."
            ),
            params_model=BrowserActionParams,
            _fn=_browser_action,
        ))
        self._register(Tool(
            name="search",
            description="Type a search query into the currently focused browser search bar.",
            params_model=SearchParams,
            _fn=_search,
        ))
        self._register(Tool(
            name="get_weather",
            description="Get current weather and temperature for a city or location.",
            params_model=WeatherParams,
            _fn=_weather,
        ))
        self._register(Tool(
            name="get_time",
            description="Get the current local time.",
            params_model=TimeParams,
            _fn=lambda: _get_time(),
        ))
        self._register(Tool(
            name="get_date",
            description="Get today's date and day of the week.",
            params_model=DateParams,
            _fn=lambda: _get_date(),
        ))
        self._register(Tool(
            name="social_media",
            description=(
                "Perform an action on Instagram or Facebook "
                "(post, like, follow, open profile, etc.)."
            ),
            params_model=SocialMediaParams,
            _fn=_social_media,
        ))
        self._register(Tool(
            name="youtube_action",
            description=(
                "Control YouTube playback: play, pause, skip, like, subscribe, "
                "go fullscreen, etc."
            ),
            params_model=YouTubeParams,
            _fn=_youtube,
        ))
        self._register(Tool(
            name="recycle_bin",
            description=(
                "Manage the Windows Recycle Bin. Actions: open, empty, restore_all, "
                "find (requires filename), delete_file (requires filename), "
                "restore_file (requires filename)."
            ),
            params_model=RecycleBinParams,
            _fn=_recycle_bin,
        ))
        self._register(Tool(
            name="trip_planner",
            description=(
                "Plan a trip or vacation itinerary. "
                "Handles multi-turn conversation for destination, dates, budget, etc."
            ),
            params_model=TripPlannerParams,
            _fn=_trip_planner,
        ))
        self._register(Tool(
            name="transport_booking",
            description=(
                "Book or search for flights, trains, or bus tickets. "
                "Handles origin, destination, date, and passenger details."
            ),
            params_model=TransportBookingParams,
            _fn=_transport_booking,
        ))
        self._register(Tool(
            name="send_email",
            description="Compose and send an email.",
            params_model=EmailParams,
            _fn=_email,
        ))
        self._register(Tool(
            name="write_code",
            description=(
                "Generate and write code to a file in an IDE. "
                "Handles Python, JavaScript, Java, HTML, CSS, C++, C#, SQL, etc."
            ),
            params_model=CodeWriterParams,
            _fn=_code_writer,
        ))
        self._register(Tool(
            name="general_qa",
            description=(
                "Answer a general knowledge question, have a conversation, "
                "or handle any request that does not match a specific automation tool."
            ),
            params_model=GeneralQAParams,
            _fn=_general_qa,
        ))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def all_tools(self) -> List[Tool]:
        return list(self._tools.values())

    def schema_for_prompt(self) -> List[Dict]:
        """Return a list of tool schemas suitable for embedding in an LLM prompt."""
        return [t.schema() for t in self._tools.values()]

    def execute(self, name: str, args: dict) -> Any:
        tool = self._tools.get(name)
        if not tool:
            raise ValueError(f"Unknown tool: '{name}'")
        return tool.execute(**args)


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_registry: Optional[ToolRegistry] = None


def get_registry() -> ToolRegistry:
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry
