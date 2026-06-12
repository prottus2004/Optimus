# Optimus2/Automation/recycle_bin_handler.py

import winshell
import pyautogui
import time
import os  # <-- Make sure OS is imported
import subprocess
from TextToSpeech import Fast_DF_TTS

RECYCLE_BIN_CLSID = "::{645FF040-5081-101B-9F08-00AA002F954E}"

def open_recycle_bin():
    """Opens the Recycle Bin window."""
    try:
        print("Opening Recycle Bin...")
        # Using subprocess for potentially better reliability than os.startfile
        subprocess.Popen(f'explorer.exe {RECYCLE_BIN_CLSID}')
        time.sleep(2) # Allow time for the window to open and gain focus
        # Try to activate the window explicitly
        try:
            recycle_windows = pyautogui.getWindowsWithTitle("Recycle Bin")
            if recycle_windows:
                recycle_windows[0].activate()
                time.sleep(0.5)
                recycle_windows[0].maximize() # Maximize for consistency
                time.sleep(0.5)
                return True
            else:
                print("Could not find Recycle Bin window to activate.")
                return False
        except Exception as activate_err:
            print(f"Error activating Recycle Bin window: {activate_err}")
            return False # Continue even if activation fails, pyautogui might still work
    except Exception as e:
        print(f"Error opening Recycle Bin: {e}")
        Fast_DF_TTS.speak("Sorry, I couldn't open the Recycle Bin.")
        return False

def empty_recycle_bin_directly():
    """Empties the Recycle Bin directly using winshell (no UI needed)."""
    try:
        print("Emptying Recycle Bin directly...")
        winshell.recycle_bin().empty(confirm=False, show_progress=False, sound=False)
        Fast_DF_TTS.speak("I have emptied the Recycle Bin.")
        print("Recycle Bin emptied.")
        return True
    except Exception as e:
        print(f"Error emptying Recycle Bin directly: {e}")
        Fast_DF_TTS.speak("Sorry, I encountered an error while trying to empty the Recycle Bin.")
        return False

def empty_recycle_bin_ui():
    """
    Opens Recycle Bin, selects all, and attempts to delete via UI.
    NOTE: This is less reliable than empty_recycle_bin_directly().
    """
    if not open_recycle_bin():
        return False
    try:
        print("Attempting to empty via UI: Selecting all...")
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.5)
        print("Attempting to empty via UI: Pressing Delete...")
        pyautogui.press('delete')
        time.sleep(1) # Wait for confirmation dialog (might appear)
        # Try to confirm deletion if a dialog appears
        try:
           confirm_windows = pyautogui.getWindowsWithTitle("Delete Multiple Items") # Common title
           if confirm_windows:
               confirm_windows[0].activate()
               time.sleep(0.2)
               pyautogui.press('enter') # Press Enter for "Yes"
               print("Confirmed deletion dialog.")
           else:
                confirm_windows_alt = pyautogui.getWindowsWithTitle("File Operation")
                if confirm_windows_alt:
                    confirm_windows_alt[0].activate()
                    time.sleep(0.2)
                    pyautogui.press('enter')
                    print("Confirmed deletion dialog (alternative).")
        except Exception as confirm_err:
            print(f"Could not explicitly confirm deletion dialog (may not be needed): {confirm_err}")

        Fast_DF_TTS.speak("Attempted to empty the Recycle Bin.")
        print("Attempted to empty Recycle Bin via UI.")
        return True

    except Exception as e:
        print(f"Error emptying Recycle Bin via UI: {e}")
        Fast_DF_TTS.speak("Sorry, I encountered an error while trying to empty the Recycle Bin.")
        return False

def restore_all_recycle_bin():
    """Opens Recycle Bin, selects all, and attempts to restore via UI."""
    if not open_recycle_bin():
        return False
    try:
        print("Attempting to restore all: Selecting all...")
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.5)
        print("Attempting to restore all: Opening context menu...")
        pyautogui.hotkey('shift', 'f10')
        time.sleep(0.5)
        print("Attempting to restore all: Navigating to Restore...")
        pyautogui.press('r')
        time.sleep(0.1)
        pyautogui.press('enter')
        time.sleep(2) # Allow time for restoration

        Fast_DF_TTS.speak("Attempted to restore all items from the Recycle Bin.")
        print("Attempted to restore all items via UI.")
        return True

    except Exception as e:
        print(f"Error restoring all items via UI: {e}")
        Fast_DF_TTS.speak("Sorry, I encountered an error while trying to restore items.")
        return False

# --- ROBUST (WINSHELL) FUNCTIONS FOR SPECIFIC FILES ---

def _find_item_obj_in_bin(filename_to_find):
    """
    Internal helper to find a specific item object in the recycle bin.
    Returns the winshell item object or None.
    """
    filename_lower = filename_to_find.lower()
    print(f"Searching for '{filename_to_find}' in Recycle Bin...")
    try:
        recycle_bin_items = list(winshell.recycle_bin())
        for item in recycle_bin_items:
            try:
                original_path = item.original_filename()
                base_filename = os.path.basename(original_path)
                if base_filename.lower() == filename_lower:
                    print(f"Found item: {original_path}")
                    return item # Return the COM object
            except Exception:
                continue # Skip problematic items (e.g., system files)
        print(f"File '{filename_to_find}' not found in Recycle Bin.")
        return None
    except Exception as e:
        print(f"Error searching Recycle Bin: {e}")
        return None

def find_item_in_bin(filename_to_find):
    """
    Finds an item by its original filename using winshell and speaks the result.
    """
    item = _find_item_obj_in_bin(filename_to_find)
    if item:
        Fast_DF_TTS.speak(f"Yes, I found {filename_to_find} in the recycle bin. Its original path was {item.original_filename()}")
    else:
        Fast_DF_TTS.speak(f"Sorry, I could not find {filename_to_find} in the recycle bin.")

def delete_specific_file_ui(filename):
    """
    Permanently deletes a specific file from the Recycle Bin.
    (Rewritten to use winshell: Restore then delete)
    """
    Fast_DF_TTS.speak(f"Attempting to permanently delete {filename}...")
    item = _find_item_obj_in_bin(filename)
    if not item:
        Fast_DF_TTS.speak(f"Sorry, I couldn't find {filename} to delete.")
        return False
    
    try:
        original_path = item.original_filename()
        bin_path = item.filename() # This is the internal $R... path

        # Step 1: Restore the file
        print(f"Restoring {filename} to {original_path} for deletion...")
        winshell.undelete(bin_path)
        
        # Give the system a moment to complete the restore
        time.sleep(1) 

        # Step 2: Permanently delete the restored file
        if os.path.exists(original_path):
            print(f"Restored successfully. Now deleting from {original_path}...")
            os.remove(original_path)
            Fast_DF_TTS.speak(f"I have successfully and permanently deleted {filename}.")
            return True
        else:
            # This might happen if the original path is complex or no longer exists
            # In this case, the file is just restored, not deleted.
            print(f"File was restored to {original_path}, but could not be found for deletion.")
            Fast_DF_TTS.speak(f"I restored {filename}, but couldn't find it to delete it permanently.")
            return False
            
    except Exception as e:
        print(f"Error during specific file deletion: {e}")
        Fast_DF_TTS.speak(f"Sorry, an error occurred while trying to delete {filename}.")
        return False

def restore_specific_file_ui(filename):
    """
    Restores a specific file from the Recycle Bin using winshell.
    (Rewritten to use winshell)
    """
    Fast_DF_TTS.speak(f"Attempting to restore {filename}...")
    item = _find_item_obj_in_bin(filename)
    if not item:
        Fast_DF_TTS.speak(f"Sorry, I couldn't find {filename} to restore.")
        return False
        
    try:
        original_path = item.original_filename()
        bin_path = item.filename() # Internal $R... path

        print(f"Restoring {filename} from {bin_path} to {original_path}...")
        winshell.undelete(bin_path)
        
        time.sleep(1) # Give it a moment

        if os.path.exists(original_path):
            print("Restore successful.")
            Fast_DF_TTS.speak(f"I have restored {filename} to its original location.")
            return True
        else:
            print("File restore reported, but file not found at original location.")
            Fast_DF_TTS.speak(f"I attempted to restore {filename}, but couldn't confirm it was successful.")
            return False
            
    except Exception as e:
        print(f"Error during specific file restore: {e}")
        Fast_DF_TTS.speak(f"Sorry, an error occurred while trying to restore {filename}.")
        return False