import pyautogui
import pygetwindow as gw
import time

def close_youtube_after_playpause():
    # Find all windows with 'YouTube' in the title
    yt_windows = [w for w in gw.getAllWindows() if "YouTube" in w.title]
    if yt_windows:
        print("Pausing any existing media first...")
        pyautogui.press('playpause') # This works if browser is focused and media is playing
        time.sleep(0.5)
        for win in yt_windows:
            try:
                win.activate()
                time.sleep(0.2)
                win.close()
                print(f"Closed window: {win.title}")
            except Exception as e:
                print(f"Failed to close {win.title}: {e}")
    else:
        print("No YouTube window found.")

if __name__ == "__main__":
    close_youtube_after_playpause()
