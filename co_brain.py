from Automation.Automation_Brain import Auto_main_brain, clear_file
from TextToSpeech.STT import listen
import threading
import os
import time
import comtypes # <-- NEW IMPORT

# List of all accepted wake word variations
WAKE_WORDS = [
    "optimus", "optimise", "optimax", "optimiser", "optimum",
    "optimiz", "optimize", "opyimal", "optimal", "opyimals", "optimals", "optus"
]

def clear_file_immediately():
    """Clears the input file immediately."""
    try:
        with open("input.txt", "w") as file:
            file.truncate(0)
        # print("DEBUG: input.txt cleared immediately.") # Optional debug print
    except Exception as e:
        print(f"Error clearing input.txt immediately: {e}")

def check_inputs():
    """
    Continuously checks the input file for new text.
    If a valid wake word is detected, it clears the file immediately
    and processes the command after removing the wake word.
    Otherwise, it ignores the text and clears the file if needed.
    """
    # --- NEW: Initialize COM for this thread ---
    comtypes.CoInitialize()
    
    last_processed_text = ""
    clear_file_immediately() # Initial clear

    try:
        while True:
            # Check for lock file
            if os.path.exists("prompt.lock"):
                time.sleep(0.1)
                continue

            current_input_text = ""
            try:
                with open("input.txt", "r") as file:
                    current_input_text = file.read().lower().strip()
            except FileNotFoundError:
                time.sleep(0.1)
                continue
            except Exception as e:
                print(f"Error reading input.txt: {e}")
                time.sleep(1)
                continue

            # --- Process only if there is NEW text in the file ---
            if current_input_text and current_input_text != last_processed_text:

                local_copy_text = current_input_text # Keep a copy before potentially clearing
                # Update the tracker *immediately* after reading new text
                # This prevents re-processing if the file *isn't* cleared below (e.g., no wake word)
                last_processed_text = current_input_text

                detected_wake_word = None
                command_to_run = None

                # --- Wake Word Detection ---
                # --- Wake Word Detection (Enterprise Upgrade) ---
                for word in WAKE_WORDS:
                    # Check if the wake word is ANYWHERE in the text
                    if word in local_copy_text:
                        detected_wake_word = word
                        
                        # Find exactly where the wake word is, and slice everything AFTER it as the command
                        wake_word_index = local_copy_text.find(word)
                        # The command is everything after the wake word + a space
                        command_to_run = local_copy_text[wake_word_index + len(word):].strip()
                        
                        # Remove conversational filler immediately following the wake word
                        command_to_run = command_to_run.lstrip(",. ")
                        if command_to_run.startswith("can you ") or command_to_run.startswith("please "):
                             command_to_run = command_to_run.replace("can you ", "", 1).replace("please ", "", 1).strip()
                        break

                # --- Execute or Ignore ---
                if detected_wake_word:
                    # *** KEY CHANGE: Clear the file NOW, before execution ***
                    clear_file_immediately()
                    # Reset tracker because we cleared the source of the text
                    last_processed_text = ""

                    print(f"Wake word '{detected_wake_word}' detected. Full input: '{local_copy_text}'")
                    if command_to_run:
                        print(f"Executing command: '{command_to_run}'")
                        try:
                            # Pass the command copy that we saved before clearing
                            Auto_main_brain(command_to_run)
                        except Exception as brain_error:
                            print(f"Error during Auto_main_brain execution: {brain_error}")
                    else:
                        print("Only wake word detected, awaiting further command.")
                else:
                    print(f"Ignoring input (no wake word at start): '{local_copy_text}'")
                    # Clear the file even if ignored, so it doesn't block the next valid command
                    # Only clear if the ignored text is still what's in the file
                    # (prevents race condition if listen wrote something new quickly)
                    try:
                        with open("input.txt", "r") as check_file:
                            check_text = check_file.read().lower().strip()
                        if check_text == local_copy_text:
                            clear_file_immediately()
                            last_processed_text = "" # Reset tracker
                    except Exception as e:
                         print(f"Error during post-ignore clear check: {e}")

            # Small delay to prevent high CPU usage
            time.sleep(0.1)
    finally:
        # --- NEW: Uninitialize COM when the thread exits ---
        comtypes.CoUninitialize()


def Optimus():
    clear_file()
    print("Optimus is online. Say 'Optimus' followed by your command.")
    t1 = threading.Thread(target=listen)
    t2 = threading.Thread(target=check_inputs)
    t1.start()
    t2.start()
    t1.join()
    t2.join()