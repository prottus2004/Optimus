import pyautogui
import psutil
import pygetwindow as gw
import time

def close_spotify_after_playpause():
    # Check if Spotify is running
    spotify_running = any("Spotify.exe" in p.name() for p in psutil.process_iter())
    if spotify_running:
        print("Pausing any existing media first...")
        pyautogui.press('playpause') # Universal media key
        time.sleep(0.5)
        # Find Spotify window and close it
        windows = gw.getWindowsWithTitle("Spotify")
        if windows:
            try:
                windows[0].close()
                print("Spotify window closed.")
            except Exception as e:
                print("Failed to close window:", e)
        else:
            print("Spotify window not found.")
    else:
        print("Spotify not running.")


