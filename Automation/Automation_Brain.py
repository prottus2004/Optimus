# ---------------------------------------------------------------------------
# Neural brain shim — imported at module level so that co_brain.py and any
# other caller that does `from Automation.Automation_Brain import Auto_main_brain`
# transparently gets the neural pipeline when available.
#
# The original Auto_main_brain implementation is preserved below as
# _legacy_Auto_main_brain and is used as a fallback.
# ---------------------------------------------------------------------------
try:
    from brain.orchestrator import process_command as _neural_process_command
    _NEURAL_BRAIN_AVAILABLE = True
except Exception as _nb_err:
    _NEURAL_BRAIN_AVAILABLE = False
    print(f"[Automation_Brain] Neural brain not available ({_nb_err}); "
          "using legacy keyword router.")

from Automation.open_App import open_App
import shutil
from Automation.Web_Open import openweb
import pyautogui as gui
from Automation.Play_Music_YT import play_music_on_youtube
from TextToSpeech import Fast_DF_TTS
from Automation.playmusic_Sfy import play_music
import os
import time
import pyperclip
import pygetwindow as gw
from os import getcwd,path
from Automation.nim_integration import get_nim_response
import pyautogui
import re
from Automation.tab_automation import perform_browser_action
from Automation.Web_Open import ask_for_chrome_profile,openweb
import psutil
import win32gui
import win32process
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import datetime
import os
from Automation.trip_planner import execute_trip_plan
import re
import subprocess # <-- Add subprocess for notepad
import pyperclip # <-- Add pyperclip to paste code
from Automation.music_handler import handle_music_playback
# --- New Imports ---
# Import the necessary functions from gemini_integration
from Automation.nim_integration import check_if_coding_request, get_nim_rag_answer, get_weather
from Automation.social_media_automation import perform_social_action
from Automation.Youtube_play_back import perform_media_action
# --- Import ALL recycle bin functions ---
from Automation.recycle_bin_handler import (
    open_recycle_bin, empty_recycle_bin_directly, empty_recycle_bin_ui, 
    restore_all_recycle_bin, find_item_in_bin, delete_specific_file_ui, 
    restore_specific_file_ui
)

def clear_file_immediately():
    """Clears the input file immediately."""
    try:
        with open("input.txt", "w") as file:
            file.truncate(0)
        # print("DEBUG: input.txt cleared immediately.") # Optional debug print
    except Exception as e:
        print(f"Error clearing input.txt immediately: {e}")

APP_PROCESS_MAP = {
    "chrome": "chrome.exe", "google chrome": "chrome.exe", "edge": "msedge.exe",
    "microsoft edge": "msedge.exe", "firefox": "firefox.exe", "brave": "brave.exe",
    "vscode": "Code.exe", "visual studio code": "Code.exe", "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE", "powerpoint": "POWERPNT.EXE", "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe", "spotify": "Spotify.exe", "discord": "Discord.exe",
    "slack": "slack.exe", "zoom": "Zoom.exe", "teams": "Teams.exe",
    "task manager": "Taskmgr.exe","notepad": "notepad.exe",
}

def find_target_window(command, action_word):
    """
    Helper function to find a window based on a command.
    It first tries to match by title, then falls back to matching by the window's process name.
    """
    target_name = command.lower().replace(action_word, "").strip()

    if not target_name:
        return gw.getActiveWindow()

    # --- Method 1: Search by window title (fast and simple) ---
    all_windows = gw.getAllWindows()
    for window in all_windows:
        if target_name in window.title.lower() and window.visible:
            return window

    # --- Method 2: Reverse Lookup - Find window by checking its process name (more reliable) ---
    process_name_to_find = APP_PROCESS_MAP.get(target_name)
    if not process_name_to_find:
        return None 

    try:
        hwnd = None
        def callback(h, p):
            nonlocal hwnd
            
            if h is not None and win32gui.IsWindowVisible(h) and win32gui.GetParent(h) == 0:
                _, pid = win32process.GetWindowThreadProcessId(h)
                try:
                    proc = psutil.Process(pid)
                    
                    if proc.name().lower() == process_name_to_find.lower():
                        hwnd = h 
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    
                    pass
            return True 

        
        win32gui.EnumWindows(callback, None)

        if hwnd:
            return gw.Window(hwnd) 

    except Exception as e:
        
        return None

    return None

def manage_window_state(command):
    """Maximizes or minimizes a specified window or the active one."""
    action = None
    action_word_original = ""

    if "maximize" in command or "maximise" in command:
        action = "maximize"
        action_word_original = "maximise" if "maximise" in command else "maximize"
        command = command.replace("maximise", "maximize")
    elif "minimize" in command or "minimise" in command:
        action = "minimize"
        action_word_original = "minimise" if "minimise" in command else "minimize"
        command = command.replace("minimise", "minimize")

    if not action:
        print("Error: No valid window action (maximize/minimize) specified.")
        return

    window_to_manage = find_target_window(command, action)

    if window_to_manage:
        try:
            if action == "maximize":
                window_to_manage.maximize()
            elif action == "minimize":
                window_to_manage.minimize()
            
            Fast_DF_TTS.speak(f"{action.capitalize()}d {window_to_manage.title}.")
        except gw.PyGetWindowException:
            
            Fast_DF_TTS.speak(f"Couldn't {action} that window, it might have been closed.")
    else:
        
        target_name = command.lower().replace(action, "").strip()
        Fast_DF_TTS.speak(f"Sorry, I couldn't find a window named {target_name}.")


def close_matching_browser_tabs(target_keyword):
    """
    Cycles through tabs in all open browser windows to find and close a specific tab.
    """
    tabs_closed = False
    browser_windows = []
    all_windows = gw.getAllWindows()
    browser_names_in_title = ["chrome", "firefox", "edge", "brave"]

    for window in all_windows:
        
        if window.title and window.visible and not window.isMinimized:
            if any(b in window.title.lower() for b in browser_names_in_title):
                browser_windows.append(window)

    if not browser_windows:
        return False

    for window in browser_windows:
        try:
            window.activate()
            time.sleep(0.3)  

            
            initial_title = gw.getActiveWindow().title
            
            for _ in range(30):
                active_win = gw.getActiveWindow()
                
                if not active_win or active_win._hWnd != window._hWnd:
                    break
                
                if target_keyword.lower() in active_win.title.lower():
                    print(f"Found matching tab: '{active_win.title}'. Closing it.")
                    gui.hotkey('ctrl', 'w')
                    time.sleep(0.5)  
                    tabs_closed = True
                    break  
                
                gui.hotkey('ctrl', 'tab')
                time.sleep(0.2)
                if gw.getActiveWindow().title == initial_title:
                    break 

        except (gw.PyGetWindowException, AttributeError) as e:
            print(f"Could not process a window; it might have been closed. Error: {e}")
            continue
            
    return tabs_closed

def close(command):
    """
    Closes an application or specific browser tabs based on the command.
    """
    command = command.lower().replace("close", "").strip()
    noise_words = ["the", "app", "application", "website", "tab", "window", "site", "named"]
    target_words = [word for word in command.split() if word not in noise_words]
    target = " ".join(target_words).strip()

    if not target:
        Fast_DF_TTS.speak("Closing the current window.")
        gui.hotkey('alt', 'f4')
        return

    Fast_DF_TTS.speak(f"Sure, trying to close {target}.")
    is_website_command = any(word in command for word in ["website", "tab", "site"]) or re.search(r"\.com|\.in|\.org|\.net", command)
    
    if is_website_command:
        if close_matching_browser_tabs(target):
            Fast_DF_TTS.speak(f"Closed all tabs related to {target}.")
            return

    try:
        matching_windows = [win for win in gw.getAllWindows() if target in win.title.lower() and win.visible]
        if matching_windows:
            matching_windows[0].close()
            Fast_DF_TTS.speak(f"Closed the {target} application.")
            return
    except Exception as e:
        print(f"Primary close method failed: {e}")

    process_name = APP_PROCESS_MAP.get(target)
    if process_name:
        try:
            if os.system(f'taskkill /F /IM "{process_name}" > nul 2>&1') == 0:
                Fast_DF_TTS.speak(f"Closed {target}.")
                return
        except Exception as e:
            print(f"Error closing process '{process_name}': {e}")

    print(f"Could not find an open window, tab, or background process for '{target}'.")
    Fast_DF_TTS.speak(f"Sorry, I couldn't find any app or website named {target} to close.")

def search(text):
    gui.press("/")
    time.sleep(0.3)
    gui.write(text)



def Open_Brain(text):
    
    browser_keywords = ["chrome", "edge", "brave", "website"]
    if any(keyword in text.lower() for keyword in browser_keywords):
        
        text = text.replace("open","").strip()
        text = text.replace("website","").strip()
        text = text.replace("open website named","").strip()
        openweb(text)
    else:
        
        text = text.replace("open","").strip()
        text = text.replace("app","").strip()
        open_App(text)

# --- UPDATED clear_file Definition ---
def clear_file(file_path=f"{getcwd()}\\input.txt"):
    """Clears the content of the specified file."""
    try:
        # Use 'w' mode which truncates the file automatically
        with open(file_path, "w") as file:
            pass # Opening in 'w' mode is enough to clear it
        print(f"Cleared file: {file_path}")
    except Exception as e:
        print(f"Error clearing file {file_path}: {e}")


# --- NEW: Function to Detect Language Extension ---
def detect_language_extension(code_string: str, command_lower: str) -> str:
    """
    Attempts to detect the programming language and return the appropriate file extension.
    """
    code_lower = code_string.lower()

    # Explicit command check first (more reliable)
    if "java" in command_lower: return ".java"
    if "python" in command_lower: return ".py"
    if "html" in command_lower: return ".html"
    if "css" in command_lower or "style sheet" in command_lower: return ".css"
    if "javascript" in command_lower or " js " in command_lower: return ".js"
    if "c++" in command_lower or " cpp " in command_lower: return ".cpp"
    if "c#" in command_lower or "c sharp" in command_lower: return ".cs"
    if "sql" in command_lower: return ".sql"

    # Heuristics based on code content
    if "public class" in code_string or "system.out.println" in code_lower: return ".java"
    if "def " in code_lower or "import " in code_lower: return ".py" # Common Python keywords
    if "<html>" in code_lower or "<!doctype html>" in code_lower: return ".html"
    if "function(" in code_lower or "const " in code_lower or "let " in code_lower or "document.getelementbyid" in code_lower: return ".js"
    if "{" in code_string and "}" in code_string and ":" in code_string: return ".css" # Basic CSS structure
    if "#include" in code_lower or "using namespace std" in code_lower or " std::" in code_lower: return ".cpp"
    if "using system;" in code_lower or "namespace " in code_lower: return ".cs"
    if "select " in code_lower or "insert into" in code_lower or "update " in code_lower or "create table" in code_lower: return ".sql"

    print("Could not reliably detect language, defaulting to .txt")
    return ".txt"

# --- MODIFIED: get_filename_from_user ---
def get_filename_from_user(timeout=30):
    """
    Asks the user for a BASE filename (no extension) via TTS and waits for input.
    Returns the base filename (lowercase, stripped, spaces replaced) or None.
    """
    lock_file_path = f"{getcwd()}\\prompt.lock"
    input_file_path = f"{getcwd()}\\input.txt"
    last_read_text = ""

    try:
        with open(lock_file_path, "w") as f: pass
        print("Created lock file for filename input.")
        clear_file(input_file_path)

        # Updated prompt for BASE filename ONLY
        Fast_DF_TTS.speak("What base name should I save the file with? I will add the extension.")
        print("Waiting for BASE filename input via voice (e.g., 'my_script', 'palindrome_check')...") # Example updated

        start_time = time.time()
        while True:
            if time.time() - start_time > timeout:
                Fast_DF_TTS.speak("No filename received. Cancelling save.")
                print("Filename input timed out.")
                return None

            current_text = ""
            try:
                with open(input_file_path, "r") as file:
                    current_text = file.read().lower().strip()
            except Exception as e:
                 print(f"Error reading input file for filename: {e}")
                 time.sleep(0.5)
                 continue

            if current_text and current_text != last_read_text:
                last_read_text = current_text
                print(f"Received potential base filename: '{current_text}'")
                clear_file(input_file_path) # Clear after reading

                if "cancel" in current_text or "never mind" in current_text or "don't save" in current_text:
                    Fast_DF_TTS.speak("Okay, cancelling the save.")
                    print("Save cancelled by user.")
                    return None

                # Clean the filename: remove dots, replace spaces/hyphens with underscores
                # More robust cleaning to handle various inputs
                base_filename = current_text.replace(" dot ", "_").replace(".", "") # Remove dots entirely for base name
                base_filename = re.sub(r'[\s\-]+', '_', base_filename) # Replace spaces/hyphens with underscore
                base_filename = re.sub(r'[^\w_]', '', base_filename) # Remove other invalid characters

                if base_filename: # Check if filename is not empty after cleaning
                    print(f"Using base filename: {base_filename}")
                    return base_filename
                else:
                    Fast_DF_TTS.speak("Please provide a valid base filename.")
                    print("Invalid base filename received, asking again...")
                    # Let timeout continue

            time.sleep(0.5)
    finally:
        if os.path.exists(lock_file_path):
            try:
                os.remove(lock_file_path)
                print("Removed lock file.")
            except Exception as e:
                print(f"Error removing lock file: {e}")

import shutil
import os

# --- ENTERPRISE UPGRADE: Smart IDE Discovery ---
def get_installed_ides():
    """Detects available IDEs by checking system PATH and common directories."""
    available_ides = {}
    
    # Map of IDE names to their executable names / common paths
    ide_signatures = {
        "vscode": ["code.exe", r"C:\Program Files\Microsoft VS Code\Code.exe", os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe")],
        "notepad++": ["notepad++.exe", r"C:\Program Files\Notepad++\notepad++.exe", r"C:\Program Files (x86)\Notepad++\notepad++.exe"],
        "sublime": ["sublime_text.exe", r"C:\Program Files\Sublime Text\sublime_text.exe"],
        "pycharm": ["pycharm64.exe"] # Usually in path if installed via JetBrains Toolbox
    }

    for ide_name, paths in ide_signatures.items():
        # Check if it's in the system PATH
        if shutil.which(paths[0]):
            available_ides[ide_name] = paths[0]
            continue
            
        # Check common hardcoded paths
        for path in paths[1:]:
            if os.path.exists(path):
                available_ides[ide_name] = path
                break

    return available_ides

def ask_user_for_ide(available_ides):
    """Conversational prompt to ask the user which IDE to use."""
    if not available_ides:
         return "notepad" # Fallback immediately if none found
         
    ide_list_str = ", ".join(list(available_ides.keys()))
    Fast_DF_TTS.speak(f"I found the following coding environments: {ide_list_str}. Which one would you prefer?")
    
    # Reuse your existing input polling mechanism to get the answer
    start_time = time.time()
    last_text = ""
    clear_file_immediately()
    
    while time.time() - start_time < 15: # 15 second timeout
        try:
            with open("input.txt", "r") as file:
                current_text = file.read().lower().strip()
                
            if current_text and current_text != last_text:
                clear_file_immediately()
                for ide in available_ides.keys():
                    if ide in current_text.replace(" ", ""): # Match "vs code" to "vscode"
                        Fast_DF_TTS.speak(f"Got it. Opening {ide}.")
                        return ide
                        
                Fast_DF_TTS.speak(f"I don't see {current_text} in the available list. I will default to Notepad.")
                return "notepad"
        except Exception:
            pass
        time.sleep(0.5)
        
    Fast_DF_TTS.speak("I didn't hear a preference. Defaulting to Notepad.")
    return "notepad"

# --- ENTERPRISE UPGRADE: Fault-Tolerant Human Typing ---
def strict_focus_type(code_string, target_window, typing_interval=0.015):
    """
    ENTERPRISE UPGRADE: Window + Tab State Tracking.
    Validates both the OS Window Handle AND the Active Tab Title before every single keystroke.
    """
    code_string = code_string.replace('\t', '    ')
    
    # 1. Capture the baseline tab title. 
    # IDEs often add a '*' to the title when you start typing to indicate 'unsaved changes'.
    # We strip the '*' and spaces so we have a clean baseline of the expected tab.
    baseline_title = target_window.title.lstrip('* ')
    
    for char in code_string:
        retries = 0
        while True:
            active_win = gw.getActiveWindow()
            
            # 2. TWO-FACTOR CHECK: Right Window AND Right Tab?
            if active_win and active_win._hWnd == target_window._hWnd:
                # Strip the unsaved '*' indicator from the current active title
                current_title = active_win.title.lstrip('* ')
                
                # If the core tab name matches our baseline, it is safe to type
                if current_title == baseline_title or baseline_title in current_title:
                    break 
                    
            print(f"WARNING: Focus/Tab mismatch! Expected Tab: '{baseline_title}', Currently on: '{active_win.title if active_win else 'None'}'")
            if retries == 0:
                Fast_DF_TTS.speak("Tab or window changed. Pausing typing sequence.")
                
            # Attempt to bring the main window back to the front
            try:
                target_window.activate()
            except Exception:
                pass
                
            time.sleep(1.0) # Wait for you to switch the tab back
            retries += 1
            if retries > 15: # 15 second timeout
                print("Critical: Failed to regain correct tab/focus. Aborting.")
                return False

        # 3. It is strictly safe to execute ONE keystroke
        try:
            if char == '\n':
                gui.press('enter')
            else:
                gui.write(char)
            time.sleep(typing_interval)
        except Exception as e:
            print(f"Typing error on character '{char}': {e}")
            
    return True

import pyperclip
import pyautogui as gui
import pygetwindow as gw
import time
from TextToSpeech import Fast_DF_TTS

def intelligent_self_correcting_type(code_string, target_window, typing_interval=0.015):
    """
    ENTERPRISE UPGRADE: Active Read-Verify-Write Loop.
    Types code, actively reads the IDE state via the clipboard, and self-corrects 
    any accidental keystrokes, deletions, or cursor displacements in real-time.
    """
    # Ensure consistent indentation and split into logical lines
    lines = code_string.replace('\t', '    ').splitlines()
    baseline_title = target_window.title.lstrip('* ')
    
    for i, line in enumerate(lines):
        # Skip purely blank lines to prevent selection glitches, just press enter
        if not line.strip():
            gui.press('enter')
            continue

        success = False
        attempts = 0
        
        while not success and attempts < 5:
            # 1. Two-Factor Focus Authentication (Window + Tab)
            active_win = gw.getActiveWindow()
            if not (active_win and active_win._hWnd == target_window._hWnd):
                print("Focus lost. Waiting for window recovery...")
                time.sleep(1.0)
                continue
                
            current_title = active_win.title.lstrip('* ')
            if baseline_title not in current_title and current_title not in baseline_title:
                print("Tab drift detected. Waiting for tab recovery...")
                time.sleep(1.0)
                continue

            # Clear clipboard memory to prevent false positives from previous loops
            pyperclip.copy("")
            
            # 2. Type the payload
            gui.write(line, interval=typing_interval)
            time.sleep(0.1) # Brief pause for the IDE's GUI to render the text
            
            # 3. The Verification Pass (The "Intelligence")
            # Shift+Home highlights the line from the cursor back to the start
            gui.hotkey('shift', 'home')
            time.sleep(0.05)
            # Copy the highlighted text to the clipboard
            gui.hotkey('ctrl', 'c')
            time.sleep(0.05)
            
            # Read what the IDE actually contains
            actual_text = pyperclip.paste().strip()
            expected_text = line.strip()
            
            # 4. Discrepancy Analysis
            if actual_text == expected_text:
                # The line is mathematically perfect. 
                # Press 'End' to unselect the text and anchor cursor safely at the end of the line
                gui.press('end') 
                gui.press('enter') # Move to the next line
                success = True
            else:
                # INTERFERENCE DETECTED! (Accidental typing, deletion, or rogue click)
                print(f"[Self-Correction Triggered] Expected: '{expected_text}', Found: '{actual_text}'")
                
                if attempts == 0: 
                    # Only speak on the first failure to avoid annoying the user
                    Fast_DF_TTS.speak("Interference detected in the editor. Self-correcting now.")
                    
                # Because the corrupted text is currently highlighted by Shift+Home, 
                # we can safely erase the error by pressing Backspace.
                gui.press('backspace')
                time.sleep(0.3) # Give the IDE time to process the deletion
                
                # Press 'End' to ensure the cursor is safely anchored before retrying
                gui.press('end') 
                
                attempts += 1
                
        # If a human is actively fighting the AI and it fails 5 times, it yields safely.
        if attempts >= 5:
            print("Critical: Too much continuous interference. Aborting sequence.")
            Fast_DF_TTS.speak("I am experiencing too much manual interference to write the code safely. Aborting sequence.")
            return False
            
    return True

def make_ide_ready_with_self_healing(chosen_ide, ide_executable):
    """
    Attempts to prepare the IDE GUI for typing. 
    If it fails due to popups or lag, it flags a failure so Optimus can use a smarter fallback.
    """
    print(f"Intelligently launching {chosen_ide}...")
    editor_window = None

    try:
        if chosen_ide == "vscode":
            # -n forces new window, --disable-extensions prevents popup lag during automation
            subprocess.Popen([ide_executable, '-n', '--disable-extensions']) 
        else:
            subprocess.Popen([ide_executable])

        # 1. Wait for the main window to appear
        for _ in range(50):
            for win in gw.getAllWindows():
                if win.visible and (chosen_ide in win.title.lower() or "visual studio code" in win.title.lower() or "notepad" in win.title.lower()):
                    editor_window = win
                    break
            if editor_window:
                break
            time.sleep(0.2)

        if not editor_window:
            print("IDE window never appeared.")
            return False, None

        editor_window.activate()
        time.sleep(2.0) # Wait for Electron/UI to fully render

        # 2. Force the creation of a new file and VERIFY it worked
        max_attempts = 3
        for attempt in range(max_attempts):
            if chosen_ide == "notepad":
                gui.hotkey('alt', 'f')
                time.sleep(0.5)
                gui.press('n')
            else:
                # Close potential welcome screens first
                gui.hotkey('ctrl', 'w') 
                time.sleep(0.5)
                gui.hotkey('ctrl', 'n') # Open new file

            time.sleep(1.5)
            
            # VERIFICATION: Did the title change to indicate a new, unsaved file?
            active_win = gw.getActiveWindow()
            if active_win and ("untitled" in active_win.title.lower() or "new" in active_win.title.lower()):
                print("IDE is verified ready for typing.")
                return True, active_win
            
            print(f"Attempt {attempt + 1} to create new file failed. Retrying...")
            
        print("Self-Diagnosis: IDE is blocked by a popup, welcome screen, or lag.")
        return False, None

    except Exception as e:
        print(f"Error during IDE prep: {e}")
        return False, None


def write_code_to_ide_and_save(code_string: str, original_command: str):
    """
    Enterprise Grade Code Writer.
    Strategy A: GUI Automation with Zero-Leakage Typing and Atomic Saves.
    Strategy B: Direct I/O Fallback if the GUI or save dialog fails.
    """
    import os
    import time
    import subprocess
    import pyperclip
    import pyautogui as gui
    from os import path
    
    available_ides = get_installed_ides()
    chosen_ide = ask_user_for_ide(available_ides)
    ide_executable = available_ides.get(chosen_ide, "notepad.exe")

    # Ask for filename FIRST so we have it ready for both strategies
    extension = detect_language_extension(code_string, original_command.lower())
    base_filename = get_filename_from_user()
    
    if not base_filename:
        return "Save cancelled."
        
    filename_with_ext = base_filename + extension
    save_location = path.join(path.expanduser("~"), "Documents")
    full_path = path.join(save_location, filename_with_ext)

    # --- Strategy A: Try Human-like GUI Interaction ---
    gui_ready, editor_window = make_ide_ready_with_self_healing(chosen_ide, ide_executable)

    if gui_ready:
        print("Executing Strategy A: Strict Focus GUI Typing")
        Fast_DF_TTS.speak("Environment is ready. Writing the code now.")
        
        # Uses the Character-by-Character Focus Validation function
        success = strict_focus_type(code_string, editor_window)
        
        if success:
            print("Initiating Atomic Save Sequence...")
            gui.hotkey('ctrl', 's')
            time.sleep(1.5) # Wait for 'Save As' OS dialog to appear
            
            # ATOMIC INJECTION: Paste the absolute path instantly
            pyperclip.copy(full_path)
            gui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            gui.press('enter')
            
            # HARD VERIFICATION: Interrogate the disk
            print("Verifying disk write...")
            file_verified = False
            for _ in range(10): # Check for up to 5 seconds (10 * 0.5s)
                if os.path.exists(full_path):
                    file_verified = True
                    break
                time.sleep(0.5)
                
            if file_verified:
                return f"Code successfully written and verified on disk as {filename_with_ext}."
            else:
                print("Save Verification Failed. Falling back to Direct I/O.")
                Fast_DF_TTS.speak("The interface failed to save the file. Forcing a direct disk write.")
                # We intentionally do not return here, allowing execution to fall through to Strategy B

    # --- Strategy B: The Self-Healing Fallback (Direct I/O) ---
    print("Executing Strategy B: Direct I/O Fallback due to GUI failure/instability.")
    if not gui_ready:
        # Only speak this if we didn't already speak the save failure warning above
        Fast_DF_TTS.speak("The coding environment is responding slowly, so I am bypassing the interface and generating the file directly.")
    
    try:
        # 1. Write the file directly to the hard drive (100% reliable)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(code_string)
            
        # 2. Command the IDE to open the newly created file
        if chosen_ide == "vscode":
            subprocess.Popen([ide_executable, full_path])
        else:
            subprocess.Popen([ide_executable, full_path])
            
        return f"Code generated directly to disk and opened in {chosen_ide} as {filename_with_ext}."
        
    except Exception as e:
        print(f"Critical Failure in Fallback Strategy: {e}")
        return f"Sorry, I encountered a critical error saving the file: {e}"
    
browser_commands = [
    "new tab", "close tab", "close window", "next tab", "previous tab",
    "zoom in", "zoom out", "refresh", "reload", "history", "bookmarks",
    "go back", "go forward", "full screen", "fullscreen", "private window", "incognito",
    "reopen tab", "new window", "address bar", "search bar", "url bar", "scroll",
    "switch to tab", "go to tab", "tab number", "last tab", "reset zoom", "normal size", 
    "hard refresh", "force reload", "stop loading", "stop page", "find on page", "find text",
    "save page", "print page", "scroll to top", "go to top", "scroll to bottom", "go to bottom",
    "bookmark this page", "add bookmark", "bookmarks bar", "bookmark manager",
    "open downloads", "show downloads", "developer tools", "dev tools", "inspect",
    "page source", "view source", "clear browsing data", "clear history", "delete data",
    "browser task manager"
]   

def _legacy_Auto_main_brain(text):
    import re
    """Legacy keyword-based logic hub for processing user commands.
    
    This function is preserved for backward compatibility and as a fallback
    when the neural brain (brain/orchestrator.py) is unavailable.
    New code should call Auto_main_brain() which delegates to the neural
    pipeline first.
    """
    final_spoken_response = ""
    try:
        cmd = text.lower()
        original_command = text # Keep original for language detection
        print(f"[Legacy] Auto_main_brain processing: '{cmd}'")

        # --- Check for Coding Intent FIRST ---
        # --- Check for Coding Intent FIRST ---
        is_code = check_if_coding_request(cmd)

        if is_code:
            print("Coding request detected in Auto_main_brain.")
            Fast_DF_TTS.speak("Okay, let me prepare to write the code.")
            code_result = get_nim_rag_answer(original_command)
            if "sorry" in code_result.lower() or "couldn't connect" in code_result.lower() or not code_result:
                final_spoken_response = code_result
            else:
                # --- CHANGED: Use the new dynamic IDE function ---
                final_spoken_response = write_code_to_ide_and_save(code_result, original_command)

        elif any(bc in cmd for bc in browser_commands):
            print(f"Browser command detected: '{cmd}'")
            # Call the function from tab_automation.py
            # This function handles its own speaking
            perform_browser_action(original_command)
            final_spoken_response = None
            
        # --- NON-CODING COMMANDS ---
        elif cmd.startswith("open"):
            Open_Brain(text)

        elif "close" in cmd:
            close(cmd)
            
        elif "maximize" in cmd or "maximise" in cmd or "minimize" in cmd or "minimise" in cmd:
            manage_window_state(cmd) 

        elif "don't want" in cmd or "do not want" in cmd or "cancel" in cmd:
            pass

        elif "next song" in cmd and "play" not in cmd:
            Fast_DF_TTS.speak("Playing the next song.")
            pyautogui.press('nexttrack')
            
        elif "play" in cmd:
            handle_music_playback(cmd, clear_file)
                    
        elif "pause the song" in cmd or ("stop" in cmd and "music" in cmd):
            Fast_DF_TTS.speak("Pausing.")
            pyautogui.press('playpause')

        elif "resume the song" in cmd or ("continue" in cmd and "playing" in cmd):
             # --- FIX: Ensure Spotify is active before resuming ---
             try:
                 spotify_windows = gw.getWindowsWithTitle('Spotify')
                 if spotify_windows:
                     window = spotify_windows[0]
                     if window.isMinimized:
                         window.restore()
                         time.sleep(0.5)
                     window.activate()
                     time.sleep(0.5) # Give slight delay for focus
                 else:
                      print("Spotify window not found to resume.")
                      Fast_DF_TTS.speak("Spotify doesn't seem to be open to resume.")
                      return # Don't send keypress if window isn't there
             except Exception as e:
                 print(f"Error activating Spotify for resume: {e}")
                 # Still try to send the keypress as a fallback

             Fast_DF_TTS.speak("Resuming.")
             pyautogui.press('playpause') # Keep this one for explicit resume

        elif "volume up" in cmd or "increase volume" in cmd:
            Fast_DF_TTS.speak("Increasing volume.")
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            current_volume = volume.GetMasterVolumeLevelScalar()
            new_volume = min(1.0, current_volume + 0.10)
            volume.SetMasterVolumeLevelScalar(new_volume, None)
            clear_file_immediately()

        elif "volume down" in cmd or "decrease volume" in cmd:
            Fast_DF_TTS.speak("Decreasing volume.")
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            current_volume = volume.GetMasterVolumeLevelScalar()
            new_volume = max(0.0, current_volume - 0.10)
            volume.SetMasterVolumeLevelScalar(new_volume, None)
            clear_file_immediately()

        elif "mute" in cmd:
            Fast_DF_TTS.speak("Toggling mute.")
            pyautogui.press('volumemute')

        elif text.startswith("search"):
            text = text.replace("search","")
            text = text.strip()
            search(text)
            time.sleep(0.5)
            pyautogui.press("enter") 

        elif "time" in cmd:
            now = datetime.datetime.now()
            current_time = now.strftime("%I:%M %p") 
            Fast_DF_TTS.speak(f"Sir, the current time is {current_time}")

        elif "date" in cmd:
            now = datetime.datetime.now()
            current_date = now.strftime("%B %d, %Y") 
            Fast_DF_TTS.speak(f"Today's date is {current_date}")
        
        elif "what day is today" in cmd or "which day is today" in cmd:
            now = datetime.datetime.now()
            current_day = now.strftime("%A") 
            Fast_DF_TTS.speak(f"Today is {current_day}")
            
        elif "instagram" in cmd or "facebook" in cmd:
            perform_social_action(text)
        
        elif "weather" in cmd or "temperature" in cmd or "forecast" in cmd:
            final_spoken_response = get_weather(cmd)
        
        elif "youtube" in cmd or "YT" in cmd or "Yt" in cmd or "yt" in cmd:
            perform_media_action(text)
        
        elif any(keyword in cmd for keyword in ["trip", "vacation", "holiday", "itinerary", "travel plan", "plan a tour"]):
            print(f"Trip planning intent detected: '{cmd}'")
            # The trip planner handles its own TTS and conversation loop
            execute_trip_plan(original_command)
            final_spoken_response = None
            

        # --- *** NEW/IMPLEMENTED RECYCLE BIN LOGIC *** ---
        elif "recycle bin" in cmd:
            # These functions handle their own speaking
            final_spoken_response = None
            
            # Helper to extract filename
            def _extract_filename_from_cmd(command, action_words):
                for word in action_words:
                    if word in command:
                        # Find filename after the action word
                        parts = command.split(word, 1)
                        if len(parts) > 1:
                            # Clean up: remove "from recycle bin" etc.
                            filename = parts[1].replace("from recycle bin", "").replace("permanently", "").strip()
                            # Find the most likely filename (e.g., "test.txt", "my file.doc")
                            # This regex finds a word with an extension
                            match = re.search(r"([\w\s\.-]+\.\w+)", filename)
                            if match:
                                return match.group(1).strip()
                            # Fallback: just return the first few words
                            return " ".join(filename.split()[:3])
                return None

            # --- Routing Logic ---
            if "empty" in cmd:
                # Use the robust direct method for any "empty" command
                print("Calling empty_recycle_bin_directly...")
                empty_recycle_bin_directly()
            
            elif "restore all" in cmd:
                print("Calling restore_all_recycle_bin (UI)...")
                restore_all_recycle_bin()
            
            elif "delete" in cmd or "permanently delete" in cmd:
                filename = _extract_filename_from_cmd(cmd, ["delete", "permanently delete"])
                if filename:
                    print(f"Calling delete_specific_file_ui for: {filename}")
                    delete_specific_file_ui(filename) # Calls the robust winshell version
                else:
                    Fast_DF_TTS.speak("Which file would you like me to permanently delete?")
            
            elif "restore" in cmd: # Must be after "restore all"
                filename = _extract_filename_from_cmd(cmd, ["restore"])
                if filename:
                    print(f"Calling restore_specific_file_ui for: {filename}")
                    restore_specific_file_ui(filename) # Calls the robust winshell version
                else:
                    Fast_DF_TTS.speak("Which file would you like me to restore?")

            elif "find" in cmd or "search for" in cmd:
                filename = _extract_filename_from_cmd(cmd, ["find", "search for"])
                if filename:
                    print(f"Calling find_item_in_bin for: {filename}")
                    find_item_in_bin(filename)
                else:
                    Fast_DF_TTS.speak("What file should I look for in the recycle bin?")
            
            elif "open" in cmd:
                print("Calling open_recycle_bin...")
                open_recycle_bin()
            
            else:
                Fast_DF_TTS.speak("What would you like to do with the recycle bin?")
            
            # --- Transport Booking Intent ---
        elif any(keyword in cmd for keyword in [
            "book", "flight", "train ticket", "bus ticket", "transport",
            "reserve ticket", "search flight", "find flight", "book ticket",
            "book a flight", "book flight", "get me a flight", "buy ticket"
        ]) and any(dest in cmd for dest in [
            "to ", "from ", "ticket", "flight"
        ]):
            print(f"[Brain] Transport booking intent detected: '{cmd}'")
            try:
                from Automation.transport_booking import execute_transport_booking
                execute_transport_booking(command=original_command)
                final_spoken_response = None
            except Exception as _tb_err:
                import traceback
                print(f"[Brain] Transport booking error:\n{traceback.format_exc()}")
                final_spoken_response = None

        # --- Fallback to General AI Response (NON-CODING) ---
        else:
            print("Command not matched, routing to NVIDIA NIM API.")
            # Use NVIDIA NIM for instant, zero-filler, Bixby/Siri style responses
            raw_response = get_nim_response(text)
            final_spoken_response = raw_response

    except Exception as e:
        print(f"An error occurred in Auto_main_brain: {e}")
        final_spoken_response = "Sorry, I ran into an error processing that."

    finally:
        # Speak the final response IF it hasn't been handled already (is not None)
        if final_spoken_response is not None:
             if final_spoken_response: # Ensure not empty string
                 
                 # --- PRO-LEVEL STREAMING ACTIVATED ---
                 import re
                 # This regex safely breaks down both sentences and paragraphs
                 sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', final_spoken_response) if s.strip()]
                 
                 # Pass the list directly to the streaming queue
                 Fast_DF_TTS.speak_stream(sentences)
                 # -----------------------------------------------
                 
             else: 
                  print("No final response generated to speak.")
        else:
            print("Speaking handled by specific function.")
        # Clear input file UNLESS waiting for filename (handled within get_filename_from_user)
        lock_file_path = f"{getcwd()}\\prompt.lock"
        if not os.path.exists(lock_file_path):
             # Don't clear if it was a recycle bin command where clear_file might interfere
              if "recycle bin" not in text.lower():
                  clear_file() # Clear input after processing general commands


# ---------------------------------------------------------------------------
# Public entry point — delegates to the neural brain, falls back to legacy.
# ---------------------------------------------------------------------------

def Auto_main_brain(text: str):
    """
    Public command dispatcher.

    Preferred path  : brain.orchestrator.process_command (neural, LLM-driven)
    Fallback path   : _legacy_Auto_main_brain (keyword if/elif router)

    Existing callers (co_brain.py, tests, etc.) continue to work unchanged
    because this function preserves the original signature.
    """
    if _NEURAL_BRAIN_AVAILABLE:
        try:
            _neural_process_command(text)
            return
        except Exception as neural_err:
            print(f"[Auto_main_brain] Neural brain error: {neural_err}. "
                  "Falling back to legacy router.")
    _legacy_Auto_main_brain(text)