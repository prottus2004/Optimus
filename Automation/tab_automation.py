import pyautogui
import time 
from TextToSpeech import Fast_DF_TTS

def open_new_tab():
    """Opens a new tab. (Ctrl+T)"""
    pyautogui.hotkey('ctrl', 't')

def close_tab():
    """Closes the current tab. (Ctrl+W)"""
    pyautogui.hotkey('ctrl', 'w')

def open_browser_menu():
    """Opens the browser's main menu. (Alt+F)"""
    pyautogui.hotkey('alt', 'f')

def zoom_in():
    """Zooms in on the page. (Ctrl++)"""
    pyautogui.hotkey('ctrl', '+')

def zoom_out():
    """Zooms out on the page. (Ctrl+-)"""
    pyautogui.hotkey('ctrl', '-')

def refresh_page():
    """Refreshes the current page. (Ctrl+R)"""
    pyautogui.hotkey('ctrl', 'r')

def switch_to_next_tab():
    """Switches to the next tab on the right. (Ctrl+Tab)"""
    pyautogui.hotkey('ctrl', 'tab')

def switch_to_previous_tab():
    """Switches to the previous tab on the left. (Ctrl+Shift+Tab)"""
    pyautogui.hotkey('ctrl', 'shift', 'tab')

def open_history():
    """Opens the history page in a new tab. (Ctrl+H)"""
    pyautogui.hotkey('ctrl', 'h')

def open_bookmarks():
    """Opens bookmarks. The exact behavior can vary (e.g., sidebar). (Ctrl+B)"""
    pyautogui.hotkey('ctrl', 'b')

def go_back():
    """Navigates to the previous page in history. (Alt+Left Arrow)"""
    pyautogui.hotkey('alt', 'left')

def go_forward():
    """Navigates to the next page in history. (Alt+Right Arrow)"""
    pyautogui.hotkey('alt', 'right')

def toggle_full_screen():
    """Enters or exits full-screen mode. (F11)"""
    pyautogui.hotkey('f11')

def open_private_window():
    """Opens a new private (Incognito) window. (Ctrl+Shift+N)"""
    pyautogui.hotkey('ctrl', 'shift', 'n')

def reopen_closed_tab():
    """Reopens the last closed tab. (Ctrl+Shift+T)"""
    pyautogui.hotkey('ctrl', 'shift', 't')

def open_new_window():
    """Opens a new browser window. (Ctrl+N)"""
    pyautogui.hotkey('ctrl', 'n')

def close_window():
    """Closes the current window, including all its tabs. (Ctrl+Shift+W)"""
    pyautogui.hotkey('ctrl', 'shift', 'w')

def switch_to_specific_tab(tab_number: int):
    """
    Switches to a specific tab by its position (1-8).
    Args:
        tab_number (int): The tab position, from 1 to 8.
    """
    if 1 <= tab_number <= 8:
        pyautogui.hotkey('ctrl', str(tab_number))
    else:
        print("Error: Tab number must be between 1 and 8.")

def switch_to_last_tab():
    """Switches to the very last tab, regardless of position. (Ctrl+9)"""
    pyautogui.hotkey('ctrl', '9')

def go_to_address_bar():
    """Selects the URL in the address bar. (Ctrl+L)"""
    pyautogui.hotkey('ctrl', 'l')

def reset_zoom():
    """Resets the page zoom to 100%. (Ctrl+0)"""
    pyautogui.hotkey('ctrl', '0')

def hard_refresh():
    """Forces a hard refresh, ignoring cached content. (Ctrl+Shift+R)"""
    pyautogui.hotkey('ctrl', 'shift', 'r')

def stop_loading():
    """Stops the current page from loading. (Esc)"""
    pyautogui.hotkey('esc')

def find_on_page():
    """Opens the 'Find' bar to search for text on the page. (Ctrl+F)"""
    pyautogui.hotkey('ctrl', 'f')

def save_page():
    """Opens the 'Save As...' dialog to save the page locally. (Ctrl+S)"""
    pyautogui.hotkey('ctrl', 's')

def print_page():
    """Opens the print dialog for the current page. (Ctrl+P)"""
    pyautogui.hotkey('ctrl', 'p')

def scroll_to_top():
    """Instantly scrolls to the top of the page. (Home)"""
    pyautogui.press('home')

def scroll_to_bottom():
    """Instantly scrolls to the bottom of the page. (End)"""
    pyautogui.press('end')

def bookmark_current_page():
    """Bookmarks the current page. (Ctrl+D)"""
    pyautogui.hotkey('ctrl', 'd')

def toggle_bookmarks_bar():
    """Shows or hides the bookmarks bar. (Ctrl+Shift+B)"""
    pyautogui.hotkey('ctrl', 'shift', 'b')

def open_bookmark_manager():
    """Opens the bookmark manager in a new tab. (Ctrl+Shift+O)"""
    pyautogui.hotkey('ctrl', 'shift', 'o')

def open_downloads():
    """Opens the downloads page in a new tab. (Ctrl+J)"""
    pyautogui.hotkey('ctrl', 'j')

def open_dev_tools():
    """Opens the Developer Tools panel. (F12 or Ctrl+Shift+I)"""
    pyautogui.press('f12')

def view_page_source():
    """Opens a new tab showing the current page's HTML source code. (Ctrl+U)"""
    pyautogui.hotkey('ctrl', 'u')

def clear_browsing_data():
    """Opens the 'Clear browsing data' settings window. (Ctrl+Shift+Delete)"""
    pyautogui.hotkey('ctrl', 'shift', 'delete')

def open_browser_task_manager():
    """
    Opens the browser's built-in task manager.
    Note: This shortcut (Shift+Esc) works in Chrome and Brave, but not Firefox.
    """
    pyautogui.hotkey('shift', 'esc')

def perform_browser_action(text):
    """
    Performs a browser action based on the input text command.
    Includes voice feedback for each action.
    """
    if "open new tab" in text or "new tab kholo" in text or "notun tab kholo" in text:
        Fast_DF_TTS.speak("Opening a new tab")
        open_new_tab()
    elif "close tab" in text or "tab band karo" in text or "tab ta bondho koro" in text:
        Fast_DF_TTS.speak("Closing the current tab")
        close_tab()
    elif "open browser menu" in text or "menu kholo" in text or "browser er menu kholo" in text:
        Fast_DF_TTS.speak("Opening the browser menu")
        open_browser_menu()
    elif "zoom in" in text or "bada karo" in text or "boro koro" in text:
        Fast_DF_TTS.speak("Zooming in")
        zoom_in()
    elif "zoom out" in text or "chota karo" in text or "choto koro" in text:
        Fast_DF_TTS.speak("Zooming out")
        zoom_out()
    elif "refresh" in text or "reload" in text or "refresh koro" in text:
        Fast_DF_TTS.speak("Refreshing the page")
        refresh_page()
    elif "next tab" in text or "agli tab" in text or "porer tab e jao" in text:
        Fast_DF_TTS.speak("Switching to the next tab")
        switch_to_next_tab()
    elif "previous tab" in text or "pichli tab" in text or "ager tab e jao" in text:
        Fast_DF_TTS.speak("Switching to the previous tab")
        switch_to_previous_tab()
    elif "open history" in text or "history kholo" in text or "history dekhao" in text:
        Fast_DF_TTS.speak("Opening history")
        open_history()
    elif "open bookmarks" in text or "bookmarks kholo" in text or "show bookmarks" in text:
        Fast_DF_TTS.speak("Opening bookmarks")
        open_bookmarks()
    elif "go back" in text or "piche jao" in text or "pechone jao" in text:
        Fast_DF_TTS.speak("Going back to the previous page")
        go_back()
    elif "go forward" in text or "aage jao" in text or "samne jao" in text:
        Fast_DF_TTS.speak("Going forward to the next page")
        go_forward()
    elif "full screen" in text or "fullscreen" in text:
        Fast_DF_TTS.speak("Toggling full screen mode")
        toggle_full_screen()
    elif "private window" in text or "incognito" in text or "private mode" in text:
        Fast_DF_TTS.speak("Opening a new private window")
        open_private_window()
    elif "reopen tab" in text or "reopen closed tab" in text or "wapas kholo" in text:
        Fast_DF_TTS.speak("Reopening the last closed tab")
        reopen_closed_tab()
    elif "new window" in text or "open a new window" in text or "notun window kholo" in text:
        Fast_DF_TTS.speak("Opening a new window")
        open_new_window()
    elif "close window" in text or "window band karo" in text or "window ta bondho koro" in text:
        Fast_DF_TTS.speak("Closing the current window")
        close_window()
    elif "switch to tab" in text or "go to tab" in text or "tab number" in text:
        found_tab = False
        for i in range(1, 9):
            if str(i) in text:
                Fast_DF_TTS.speak(f"Switching to tab number {i}")
                switch_to_specific_tab(i)
                found_tab = True
                break
        if not found_tab:
            Fast_DF_TTS.speak("Could not find a tab number from 1 to 8 in the command.")
            print("Could not find a tab number (1-8) in the command.")
    elif "last tab" in text or "aakhri tab" in text or "sesh tab e jao" in text:
        Fast_DF_TTS.speak("Switching to the last tab")
        switch_to_last_tab()
    elif "address bar" in text or "search bar" in text or "url bar" in text:
        Fast_DF_TTS.speak("Focusing on the address bar")
        go_to_address_bar()
    elif "reset zoom" in text or "normal size" in text or "default zoom" in text:
        Fast_DF_TTS.speak("Resetting zoom to default")
        reset_zoom()
    elif "hard refresh" in text or "force reload" in text or "force refresh" in text:
        Fast_DF_TTS.speak("Performing a hard refresh")
        hard_refresh()
    elif "stop loading" in text or "stop" in text or "ruk jao" in text:
        Fast_DF_TTS.speak("Stopping page loading")
        stop_loading()
    elif "find on page" in text or "find" in text or "search on page" in text:
        Fast_DF_TTS.speak("Opening find on page")
        find_on_page()
    elif "save page" in text or "save this page" in text:
        Fast_DF_TTS.speak("Opening the save page dialog")
        save_page()
    elif "print page" in text or "print this" in text:
        Fast_DF_TTS.speak("Opening the print dialog")
        print_page()
    elif "scroll to top" in text or "go to top" in text or "sabse upar jao" in text:
        Fast_DF_TTS.speak("Scrolling to the top")
        scroll_to_top()
    elif "scroll to bottom" in text or "go to bottom" in text or "sabse niche jao" in text:
        Fast_DF_TTS.speak("Scrolling to the bottom")
        scroll_to_bottom()
    elif "bookmark this page" in text or "add bookmark" in text or "bookmark koro" in text:
        Fast_DF_TTS.speak("Bookmarking this page")
        bookmark_current_page()
    elif "bookmarks bar" in text or "toggle bookmark" in text:
        Fast_DF_TTS.speak("Toggling the bookmarks bar")
        toggle_bookmarks_bar()
    elif "bookmark manager" in text or "open all bookmarks" in text:
        Fast_DF_TTS.speak("Opening the bookmark manager")
        open_bookmark_manager()
    elif "open downloads" in text or "show downloads" in text or "downloads kholo" in text:
        Fast_DF_TTS.speak("Opening downloads")
        open_downloads()
    elif "developer tools" in text or "dev tools" in text or "inspect" in text:
        Fast_DF_TTS.speak("Opening developer tools")
        open_dev_tools()
    elif "page source" in text or "view source" in text or "source code" in text:
        Fast_DF_TTS.speak("Viewing page source")
        view_page_source()
    elif "clear browsing data" in text or "clear history" in text or "delete data" in text:
        Fast_DF_TTS.speak("Opening clear browsing data")
        clear_browsing_data()
    elif "browser task manager" in text or "task manager" in text:
        Fast_DF_TTS.speak("Opening the browser task manager")
        open_browser_task_manager()
    else:
        print(f"Command not recognized: '{text}'")
        pass