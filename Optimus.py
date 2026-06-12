import threading
import comtypes

from internet_check import is_Online
from Alert import Alert
from co_brain import Optimus

# ---------------------------------------------------------------------------
# Neural response generator for startup announcements.
# Falls back to the legacy hardcoded dialog lists if unavailable.
# ---------------------------------------------------------------------------
try:
    from brain.response_generator import speak_startup as _neural_speak_startup
    _NEURAL_STARTUP_AVAILABLE = True
except Exception:
    _NEURAL_STARTUP_AVAILABLE = False

# Legacy fallback imports (kept for backward compatibility)
from Data.dlg_data import online_dlg, offline_dlg
import random
from TextToSpeech.Fast_DF_TTS import speak as _legacy_speak


def _speak_startup(online: bool):
    """Speak the startup announcement using the neural generator or legacy fallback."""
    if _NEURAL_STARTUP_AVAILABLE:
        try:
            _neural_speak_startup(online=online)
            return
        except Exception as exc:
            print(f"[Optimus] Neural startup failed ({exc}); using legacy dialog.")

    # Legacy fallback
    if online:
        msg = random.choice(online_dlg)
    else:
        msg = random.choice(offline_dlg)
    _legacy_speak(msg)


def main():
    # Initialize COM for the main thread (required for Windows audio/automation)
    comtypes.CoInitialize()

    try:
        if is_Online():
            # Speak startup greeting and show desktop alert concurrently
            t1 = threading.Thread(target=_speak_startup, args=(True,))
            t2 = threading.Thread(
                target=Alert,
                args=(random.choice(online_dlg),),  # Alert still uses legacy string
            )
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            # Start the continuous listening loop
            Optimus()

        else:
            offline_msg = random.choice(offline_dlg)
            _speak_startup(online=False)
            Alert(offline_msg)
            print(offline_msg)
            return offline_msg

    finally:
        # Uninitialize COM when the main thread exits
        comtypes.CoUninitialize()


if __name__ == "__main__":
    main()