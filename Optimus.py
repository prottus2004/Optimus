import threading
from internet_check import is_Online
from Alert import Alert
from Data.dlg_data import online_dlg, offline_dlg
import random
from co_brain import Optimus
from TextToSpeech.Fast_DF_TTS import speak
import comtypes  # <-- NEW IMPORT

ran_online_dlg = random.choice(online_dlg)
ran_offline_dlg = random.choice(offline_dlg)


def main():
    # --- NEW: Initialize COM for the main thread ---
    comtypes.CoInitialize()
    
    try:
        if is_Online(): 
            t1 = threading.Thread(target=speak, args=(ran_online_dlg,))
            t2 = threading.Thread(target=Alert, args=(ran_online_dlg,))
            t1.start()
            t2.start()
            
            t1.join()
            t2.join()
            
            # Start the continuous listening loop
            Optimus()

        else:
            Alert(ran_offline_dlg)
            print(ran_offline_dlg)
            return ran_offline_dlg
            
    finally:
        # --- NEW: Uninitialize COM when the main thread exits ---
        comtypes.CoUninitialize()

if __name__ == "__main__":
    main()