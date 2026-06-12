# youtube_video_playback.py
# A comprehensive set of YouTube playback automation functions
# Uses pyautogui to send keystrokes to the active browser window (YouTube)
# Ensure the browser / YouTube tab is focused before calling these functions.

import pyautogui
import webbrowser
import time
from typing import Optional
from TextToSpeech import Fast_DF_TTS

# Small safety delay to give user time to switch to the browser if desired.
DEFAULT_ACTION_DELAY = 0.05

def _press(key: str, delay: float = DEFAULT_ACTION_DELAY):
    """Helper to press a single key with a tiny delay."""
    pyautogui.press(key)
    time.sleep(delay)

def _hotkey(*keys: str, delay: float = DEFAULT_ACTION_DELAY):
    """Helper to send a hotkey combination."""
    pyautogui.hotkey(*keys)
    time.sleep(delay)

# ------------------------------
# Basic playback
# ------------------------------
def play_pause():
    """Toggle play/pause (space or 'k'). Use 'k' when focus might be on page inputs."""
    _press('k')

def stop_video():
    """Stop playback by pausing and seeking to start (pause + home)."""
    _press('k')
    _press('home')

def toggle_mute():
    """Toggle mute/unmute on current video."""
    _press('m')

def volume_up():
    """Increase system/browser volume using Up arrow (works in most players)."""
    _press('up')

def volume_down():
    """Decrease system/browser volume using Down arrow (works in most players)."""
    _press('down')

# ------------------------------
# Seeking controls
# ------------------------------
def seek_forward():
    """Seek forward a small step (Right arrow)."""
    _press('right')

def seek_backward():
    """Seek backward a small step (Left arrow)."""
    _press('left')

def seek_forward_10s():
    """Seek forward 10 seconds (l is the YouTube standard)."""
    _press('l')

def seek_backward_10s():
    """Seek backward 10 seconds (j is the YouTube standard)."""
    _press('j')

def seek_forward_frame():
    """Step forward one frame (period '.' when frame stepping is enabled)."""
    _press('.')

def seek_backward_frame():
    """Step backward one frame (comma ',' when frame stepping is enabled)."""
    _press(',')

def seek_to_beginning():
    """Jump to the start of the video (Home)."""
    _press('home')

def seek_to_end():
    """Jump to the end of the video (End)."""
    _press('end')

def seek_to_percentage(n: int):
    """
    Jump to a percentage of the video using number key 0-9.
      0 -> 0% or 100% (usually 0), 1 -> 10%, ... 9 -> 90%
    n must be in 0..9
    """
    if not (0 <= n <= 9):
        raise ValueError("n must be between 0 and 9 inclusive")
    _press(str(n))

# ------------------------------
# Chapters / playlist navigation
# ------------------------------
def seek_to_previous_chapter():
    """Go to previous chapter (Ctrl + Left)."""
    _hotkey('ctrl', 'left')

def seek_to_next_chapter():
    """Go to next chapter (Ctrl + Right)."""
    _hotkey('ctrl', 'right')

def move_to_next_video():
    """Move to next video in the playlist (Shift + n)."""
    _hotkey('shift', 'n')

def move_to_previous_video():
    """Move to previous video in the playlist (Shift + p)."""
    _hotkey('shift', 'p')

# ------------------------------
# Playback speed
# ------------------------------
def decrease_playback_speed():
    """
    Decrease playback speed. On many players the shortcut is Shift + ',' (comma).
    """
    _hotkey('shift', ',')

def increase_playback_speed():
    """
    Increase playback speed. On many players the shortcut is Shift + '.' (period).
    """
    _hotkey('shift', '.')

# ------------------------------
# View modes and UI toggles
# ------------------------------
def toggle_fullscreen_youtube():
    """Toggle fullscreen mode ('f' on YouTube)."""
    _press('f')

def toggle_captions():
    """Toggle captions/subtitles ('c' on YouTube)."""
    _press('c')

def theater_mode():
    """Toggle theater mode ('t' on YouTube)."""
    _press('t')

def toggle_mini_player():
    """Toggle mini-player / mini mode ('i' toggles mini-player on YouTube sometimes)."""
    _press('i')

def enter_picture_in_picture():
    """
    Try to enter Picture-in-Picture (PIP). We attempt 'p' (some extensions use it).
    """
    _press('p')

def exit_picture_in_picture():
    """
    Exit Picture-in-Picture. We'll try Esc as a generic fallback.
    """
    _press('esc')

# ------------------------------
# Video interactions (like/subscribe)
# ------------------------------
def like_video():
    """
    Like a video. Attempts 'shift+l' as a convention.
    """
    _hotkey('shift', 'l')

def dislike_video():
    """
    Dislike a video. Attempts 'shift+d' as a convention.
    """
    _hotkey('shift', 'd')

def subscribe_channel():
    """
    Subscribe to the channel. Placeholder.
    """
    raise NotImplementedError(
        "subscribe_channel() requires UI click or browser automation. Use Selenium or pyautogui.locateOnScreen with a subscribe button image."
    )

# ------------------------------
# Info & settings
# ------------------------------
def open_video_settings():
    """Open settings menu (press 's' as a placeholder)."""
    _press('s')

def toggle_stats_for_nerds():
    """
    Toggle Stats for Nerds. Placeholder.
    """
    raise NotImplementedError(
        "toggle_stats_for_nerds() cannot be done via a standard keyboard shortcut. Use a browser automation approach or GUI click."
    )

def open_comments():
    """Focus the comments section: press 'End' to jump down — often lands near comments."""
    _press('end')

def open_description():
    """Open video description. As a fallback we jump down a bit."""
    _press('pagedown')

# ------------------------------
# Playlist / watch-later / save
# ------------------------------
def save_to_watch_later():
    """
    Save current video to Watch Later. Placeholder.
    """
    raise NotImplementedError(
        "save_to_watch_later() should be implemented via browser automation (Selenium or image-based clicking)."
    )

def add_to_playlist(playlist_name: Optional[str] = None):
    """
    Add current video to playlist. Placeholder.
    """
    raise NotImplementedError(
        "add_to_playlist() requires UI clicks. Use Selenium or pyautogui with screenshots to implement."
    )

# ------------------------------
# Browser control helpers
# ------------------------------
def open_youtube(url: str = "https://www.youtube.com", new: int = 0):
    """Open a YouTube URL in the default browser. new=0 current tab, 1 new tab, 2 new window."""
    webbrowser.open(url, new=new)
    time.sleep(1.0)

def focus_browser_window():
    """
    Try to ensure browser window is focused.
    """
    # _hotkey('alt', 'tab')  # If automatic window switching is desired
    time.sleep(0.2)

# ------------------------------
# Bulk mapping & convenience
# ------------------------------
SHORTCUT_MAP = {
    "play_pause": play_pause,
    "stop_video": stop_video,
    "mute_toggle": toggle_mute,
    "volume_up": volume_up,
    "volume_down": volume_down,
    "seek_forward": seek_forward,
    "seek_backward": seek_backward,
    "seek_forward_10s": seek_forward_10s,
    "seek_backward_10s": seek_backward_10s,
    "frame_forward": seek_forward_frame,
    "frame_backward": seek_backward_frame,
    "next_video": move_to_next_video,
    "prev_video": move_to_previous_video,
    "fullscreen": toggle_fullscreen_youtube,
    "captions": toggle_captions,
    "theater": theater_mode,
    "mini_player": toggle_mini_player,
    "pip_enter": enter_picture_in_picture,
    "pip_exit": exit_picture_in_picture,
    "like": like_video,
    "dislike": dislike_video,
    "video_settings": open_video_settings,
    "comments": open_comments,
    "description": open_description,
    "chapter_next": seek_to_next_chapter,
    "chapter_prev": seek_to_previous_chapter,
    "speed_up": increase_playback_speed,
    "speed_down": decrease_playback_speed,
    "seek_start": seek_to_beginning,
    "seek_end": seek_to_end,
    "youtube": open_youtube,
    "browser_focus": focus_browser_window,
    # Placeholders (those that raise NotImplementedError):
    "subscribe": subscribe_channel,
    "stats_nerds": toggle_stats_for_nerds,
    "save_watch_later": save_to_watch_later,
    "add_playlist": add_to_playlist,
}

def perform_shortcut(command: str, *args, **kwargs):
    """Generic call to perform a shortcut by name (key in SHORTCUT_MAP)."""
    fn = SHORTCUT_MAP.get(command)
    if fn is None:
        raise ValueError(f"Unknown command: {command}")
    return fn(*args, **kwargs)

def perform_media_action(command: str, *args, **kwargs):
    """Dispatch YouTube playback command using if-elif-else."""
    # The full if-elif tree:
    if command == "play_pause":
        return play_pause()
    elif command == "stop_video":
        return stop_video()
    elif command == "mute_toggle":
        return toggle_mute()
    elif command == "volume_up":
        return volume_up()
    elif command == "volume_down":
        return volume_down()
    elif command == "seek_forward":
        return seek_forward()
    elif command == "seek_backward":
        return seek_backward()
    elif command == "seek_forward_10s":
        return seek_forward_10s()
    elif command == "seek_backward_10s":
        return seek_backward_10s()
    elif command == "frame_forward":
        return seek_forward_frame()
    elif command == "frame_backward":
        return seek_backward_frame()
    elif command == "next_video":
        return move_to_next_video()
    elif command == "prev_video":
        return move_to_previous_video()
    elif command == "fullscreen":
        return toggle_fullscreen_youtube()
    elif command == "captions":
        return toggle_captions()
    elif command == "theater":
        return theater_mode()
    elif command == "mini_player":
        return toggle_mini_player()
    elif command == "pip_enter":
        return enter_picture_in_picture()
    elif command == "pip_exit":
        return exit_picture_in_picture()
    elif command == "like":
        return like_video()
    elif command == "dislike":
        return dislike_video()
    elif command == "video_settings":
        return open_video_settings()
    elif command == "comments":
        return open_comments()
    elif command == "description":
        return open_description()
    elif command == "chapter_next":
        return seek_to_next_chapter()
    elif command == "chapter_prev":
        return seek_to_previous_chapter()
    elif command == "speed_up":
        return increase_playback_speed()
    elif command == "speed_down":
        return decrease_playback_speed()
    elif command == "seek_start":
        return seek_to_beginning()
    elif command == "seek_end":
        return seek_to_end()
    elif command == "youtube":
        return open_youtube(*args, **kwargs)
    elif command == "browser_focus":
        return focus_browser_window()
    elif command == "subscribe":
        return subscribe_channel()
    elif command == "stats_nerds":
        return toggle_stats_for_nerds()
    elif command == "save_watch_later":
        return save_to_watch_later()
    elif command == "add_playlist":
        return add_to_playlist(*args, **kwargs)
    else:
        pass
        Fast_DF_TTS.speak(f"Command not recognized")
        print(f"command not recognized")
        