import pyautogui
import time
import pygetwindow as gw

print("Move your mouse over the target button/area in 5 seconds...")
time.sleep(5)
x_abs, y_abs = pyautogui.position()
print(f"Absolute Mouse Position: ({x_abs}, {y_abs})")

try:
    insta_window = gw.getWindowsWithTitle("Instagram")[0]
    win_left, win_top = insta_window.topleft
    win_width, win_height = insta_window.size
    print(f"Window Top-Left: ({win_left}, {win_top})")
    print(f"Window Size: ({win_width}, {win_height})")

    if win_width > 0 and win_height > 0:
         x_rel = (x_abs - win_left) / win_width
         y_rel = (y_abs - win_top) / win_height
         print(f"Calculated Relative Coords: ({x_rel:.2f}, {y_rel:.2f})")
    else:
         print("Could not get valid window dimensions.")

except (IndexError, gw.PyGetWindowException):
    print("Could not find the Instagram window.")