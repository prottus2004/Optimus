from Automation.Automation_Brain import Auto_main_brain, clear_file
from TextToSpeech.STT import listen
import threading
import os
import time
import comtypes  # <-- COM init for Windows audio/automation

# ---------------------------------------------------------------------------
# Neural brain import — routes commands through the LLM agentic pipeline.
# Falls back to the legacy Auto_main_brain if the brain package is unavailable.
# ---------------------------------------------------------------------------
try:
    from brain.orchestrator import process_command as _neural_process_command
    _NEURAL_BRAIN_AVAILABLE = True
    print("[co_brain] Neural agentic brain loaded successfully.")
except Exception as _brain_import_err:
    _NEURAL_BRAIN_AVAILABLE = False
    print(f"[co_brain] WARNING: Neural brain unavailable ({_brain_import_err}). "
          "Falling back to legacy Auto_main_brain.")


def _dispatch_command(command: str):
    """
    Route a command to the neural brain (preferred) or the legacy
    Auto_main_brain (fallback).  Both paths are kept so existing imports
    and integrations continue to work.
    """
    if _NEURAL_BRAIN_AVAILABLE:
        try:
            _neural_process_command(command)
            return
        except Exception as neural_err:
            print(f"[co_brain] Neural brain error: {neural_err}. "
                  "Falling back to legacy Auto_main_brain.")
    # Legacy fallback
    Auto_main_brain(command)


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
    except Exception as e:
        print(f"Error clearing input.txt immediately: {e}")


def check_inputs():
    """
    Continuously checks the input file for new text.
    If a valid wake word is detected, it clears the file immediately
    and processes the command after removing the wake word.
    Otherwise, it ignores the text and clears the file if needed.
    """
    # Initialize COM for this thread (required for Windows audio/automation)
    comtypes.CoInitialize()

    last_processed_text = ""
    clear_file_immediately()  # Initial clear

    try:
        while True:
            # Check for lock file (used by get_filename_from_user and similar)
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

            # Process only if there is NEW text in the file
            if current_input_text and current_input_text != last_processed_text:

                local_copy_text = current_input_text
                last_processed_text = current_input_text

                detected_wake_word = None
                command_to_run = None

                # Wake Word Detection
                for word in WAKE_WORDS:
                    if word in local_copy_text:
                        detected_wake_word = word
                        wake_word_index = local_copy_text.find(word)
                        command_to_run = local_copy_text[wake_word_index + len(word):].strip()
                        command_to_run = command_to_run.lstrip(",. ")
                        if command_to_run.startswith("can you "):
                            command_to_run = command_to_run.replace("can you ", "", 1).strip()
                        if command_to_run.startswith("please "):
                            command_to_run = command_to_run.replace("please ", "", 1).strip()
                        break

                # Execute or Ignore
                if detected_wake_word:
                    clear_file_immediately()
                    last_processed_text = ""

                    print(f"Wake word '{detected_wake_word}' detected. "
                          f"Full input: '{local_copy_text}'")
                    if command_to_run:
                        print(f"Executing command: '{command_to_run}'")
                        try:
                            _dispatch_command(command_to_run)
                        except Exception as brain_error:
                            print(f"Error during command dispatch: {brain_error}")
                    else:
                        print("Only wake word detected, awaiting further command.")
                else:
                    print(f"Ignoring input (no wake word): '{local_copy_text}'")
                    try:
                        with open("input.txt", "r") as check_file:
                            check_text = check_file.read().lower().strip()
                        if check_text == local_copy_text:
                            clear_file_immediately()
                            last_processed_text = ""
                    except Exception as e:
                        print(f"Error during post-ignore clear check: {e}")

            time.sleep(0.1)
    finally:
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