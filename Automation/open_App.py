import  pyautogui as gui
import subprocess
import time
from TextToSpeech import Fast_DF_TTS

def open_App(text):
    try:
        Fast_DF_TTS.speak(f"Sure, opening {text}")
        subprocess.run(text)
    except Exception as e:
        gui.press("win")
        time.sleep(0.2)
        gui.write(text)
        time.sleep(0.2)
        gui.press("enter")
        


