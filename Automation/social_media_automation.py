import pyautogui as gui
import pygetwindow as gw
import time
import os
# from TextToSpeech import Fast_DF_TTS # Assuming you have this module

# --- Mock TextToSpeech for standalone testing ---
class Mock_TTS:
    def speak(self, text):
        print(f"TTS: {text}")
Fast_DF_TTS = Mock_TTS()
# -------------------------------------------------

class InstagramAutomator:
    """
    Handles Instagram automation.
    IMPORTANT: The coordinates in 'self.ui_positions' MUST be calibrated
               for your specific screen resolution and Instagram layout using
               a tool to find relative coordinates.
    """
    def __init__(self, app_name="Instagram"):
        self.window = self._get_and_prepare_window(app_name)
        if self.window:
            # --- !!! COORDINATE CALIBRATION REQUIRED !!! ---
            # These are EXAMPLE coordinates. You MUST replace them with values
            # calculated for YOUR screen and Instagram layout.
            # Use a helper script to find relative (x, y) positions.
            self.ui_positions = {
                # Left navigation bar icons (Top to Bottom)
                'home_button': (0.04, 0.18),      # Example: Home Icon
                'search_button': (0.04, 0.24), 
                'explore' : (0.06, 0.29),    # Example: Search Icon
                # 'messages_button': (0.04, 0.35), # Example: Messages Icon (ADD THIS if needed)
                'reels_button': (0.03, 0.34),      # Example: Reels Icon <--- ADJUST THIS
                'create_button': (0.04, 0.49), 

                # Content Area
                'post_center': (0.46, 0.31),       # Example: Center of a visible post for liking
                'first_post_profile': (0.31, 0.47),# Example: First post on a profile grid

                # Interaction Elements (may vary depending on context)
                'comment_box': (0.55, 0.95),      # Example: Comment input field under a post
                'post_button': (0.85, 0.95),       # Example: "Post" button for comments (often far right)

                # Dialogs (like Create Post) - Coordinates relative to the main window
                'create_new_post_dialog_center': (0.5, 0.5), # Center of the initial dialog
                'select_from_computer_button': (0.5, 0.55), # Button within the dialog
                'next_button_dialog': (0.85, 0.07), # Top-right area of the create/edit dialog
                'share_button_dialog': (0.85, 0.07),# Top-right area of the final share dialog
                'caption_box_dialog': (0.7, 0.35)   # Caption area (often in a right-hand pane)
            }
            # --- !!! END OF COORDINATES TO CALIBRATE !!! ---

    def _get_and_prepare_window(self, app_name: str):
        """Finds, activates, and maximizes the application window."""
        try:
            windows = gw.getWindowsWithTitle(app_name)
            if not windows:
                print(f"Error: Could not find any open window with '{app_name}' in the title.")
                Fast_DF_TTS.speak(f"The {app_name} application does not seem to be open.")
                return None

            window = windows[0]
            print(f"Found window: '{window.title}'")
            if window.isMinimized:
                window.restore()
                time.sleep(0.5)
            window.activate()
            time.sleep(0.5) # Extra delay after activation
            if not window.isMaximized:
                window.maximize()
                time.sleep(1) # Wait longer after maximizing
            return window
        except Exception as e:
            print(f"Error preparing window: {e}")
            Fast_DF_TTS.speak(f"There was an issue focusing the {app_name} window.")
            return None


    def _click_relative(self, position_key: str, clicks=1, interval=0.1, duration=0.2):
        """Clicks a point relative to the window's top-left corner."""
        if not self.window or position_key not in self.ui_positions:
             print(f"Error: Window not ready or position key '{position_key}' not found.")
             return
        try:
            # Refresh window state just before clicking
            self.window.activate() # Ensure it's focused
            time.sleep(0.1)
            win_left, win_top = self.window.topleft
            win_width, win_height = self.window.size

            if win_width <= 0 or win_height <= 0:
                print("Error: Invalid window dimensions.")
                return

            x_rel, y_rel = self.ui_positions[position_key]
            x_abs = win_left + win_width * x_rel
            y_abs = win_top + win_height * y_rel

            print(f"Clicking '{position_key}' at ({int(x_abs)}, {int(y_abs)})")
            # Move mouse smoothly then click
            gui.moveTo(x_abs, y_abs, duration=duration)
            gui.click(clicks=clicks, interval=interval)
            time.sleep(0.2) # Increased generic wait after click

        except Exception as e:
            print(f"Error during click operation for '{position_key}': {e}")
            Fast_DF_TTS.speak("Sorry, I encountered an error trying to click.")

    def go_home(self):
        """Navigates to the Home feed."""
        Fast_DF_TTS.speak("Going to the home feed.")
        self._click_relative('home_button')

    def open_reels(self):
        """Opens the Reels section."""
        Fast_DF_TTS.speak("Opening Reels.")
        # !!! THIS IS THE COORDINATE TO CHECK FIRST FOR YOUR REELS ISSUE !!!
        self._click_relative('reels_button')

    def scroll_feed(self, direction: str = 'down'):
        """Scrolls the feed or reels."""
        if not self.window: return
        Fast_DF_TTS.speak(f"Scrolling {direction}.")
        try:
            # Click near the center first to ensure focus is on the scrollable area
            self.window.activate()
            time.sleep(0.2)
            center_x = self.window.left + self.window.width * 0.5
            center_y = self.window.top + self.window.height * 0.5
            gui.click(center_x, center_y) # Click center to focus
            time.sleep(0.3)

            scroll_amount = -600 if direction == 'down' else 600 # Slightly larger scroll
            gui.scroll(scroll_amount)
            time.sleep(1.5) # Wait after scroll
        except Exception as e:
             print(f"Error during scroll: {e}")

    def like_unlike_post(self):
        """Likes or unlikes the currently visible post by double-clicking the center."""
        Fast_DF_TTS.speak("Okay.")
        # Double click requires precise coordinates and timing
        self._click_relative('post_center', clicks=2, interval=0.15) # Slightly slower double click

    def navigate_post(self, direction: str):
        """Clicks next or previous on an open post using arrow keys (more reliable)."""
        if not self.window: return
        Fast_DF_TTS.speak(f"{direction.capitalize()} post.")
        try:
            self.window.activate() # Ensure focus
            time.sleep(0.2)
            key_to_press = 'right' if direction == 'next' else 'left'
            gui.press(key_to_press)
            time.sleep(1)
        except Exception as e:
            print(f"Error pressing arrow key: {e}")


    def close_content(self):
        """Closes an open post, story, or dialog using the Escape key (more reliable)."""
        if not self.window: return
        Fast_DF_TTS.speak("Closing.")
        try:
            self.window.activate() # Ensure focus
            time.sleep(0.2)
            gui.press('esc')
            time.sleep(1)
        except Exception as e:
            print(f"Error pressing Escape key: {e}")

    def open_first_post_on_profile(self):
        """Opens the first post on a profile page."""
        Fast_DF_TTS.speak("Opening the first post.")
        self._click_relative('first_post_profile')

    def comment_on_post(self, comment_text: str):
        """Types and posts a comment on the currently open post."""
        if not comment_text:
            Fast_DF_TTS.speak("What should I comment?")
            # Optionally, implement logic to wait for voice input here
            return
        Fast_DF_TTS.speak(f"Commenting: {comment_text}")
        self._click_relative('comment_box', duration=0.1) # Faster move to comment box
        time.sleep(0.5)
        try:
            gui.write(comment_text, interval=0.08) # Slightly faster typing
            time.sleep(1)
            self._click_relative('post_button')
            Fast_DF_TTS.speak("Comment posted.")
        except Exception as e:
            print(f"Error during commenting: {e}")
            Fast_DF_TTS.speak("Sorry, I couldn't post the comment.")


    def create_new_post(self, file_path: str, caption: str):
        """Creates a new post with a single image and caption."""
        Fast_DF_TTS.speak("Okay, creating a new post.")

        if not os.path.exists(file_path):
            print(f"ERROR: File path does not exist: {file_path}")
            Fast_DF_TTS.speak("I couldn't find the file to post. Cancelling.")
            return

        try:
            # 1. Click Create button
            self._click_relative('create_button')
            time.sleep(2.5) # Wait for dialog

            # 2. Click 'Select from computer' (use the specific button coordinate)
            self._click_relative('select_from_computer_button')
            time.sleep(2.5) # Wait for file dialog

            # 3. Type file path and press Enter
            gui.write(file_path)
            time.sleep(1.5)
            gui.press('enter')
            time.sleep(4) # Wait longer for image preview

            # 4. Click Next (Crop/Filter stage)
            self._click_relative('next_button_dialog')
            time.sleep(2.5)

             # 5. Click Next again (Edit stage - brightness etc)
             # Instagram often has two 'Next' steps before caption
            self._click_relative('next_button_dialog') # Use the same coord if it's the same spot
            time.sleep(2.5)

            # 6. Write caption
            self._click_relative('caption_box_dialog')
            time.sleep(1)
            gui.write(caption, interval=0.08)
            time.sleep(1.5)

            # 7. Click Share
            self._click_relative('share_button_dialog')
            Fast_DF_TTS.speak("Your post has been shared.")
            time.sleep(6) # Wait longer for upload

        except Exception as e:
            print(f"Error creating post: {e}")
            Fast_DF_TTS.speak("Sorry, I encountered an error while creating the post.")
            # Try to close any open dialogs
            self.close_content()

    def search_profile(self, query: str):
         """Searches for a profile."""
         Fast_DF_TTS.speak(f"Searching for {query}.")
         self._click_relative('search_button')
         time.sleep(1)
         try:
             # Clear existing text and type new query more robustly
             # Click again to ensure focus
             self._click_relative('search_button', duration=0.1)
             time.sleep(0.5)
             gui.hotkey('ctrl', 'a')
             time.sleep(0.2)
             gui.press('backspace')
             time.sleep(0.2)
             gui.write(query, interval=0.08)
             time.sleep(4) # Wait for search results
             Fast_DF_TTS.speak("Search results should be visible.")
             # Note: Selecting from results usually requires image recognition or clicking first result blindly
             # For now, just performing the search.

         except Exception as e:
              print(f"Error during search input: {e}")
              Fast_DF_TTS.speak("Sorry, I couldn't perform the search.")


# --- Main Dispatcher Function ---

def perform_social_action(command: str):
    """Parses the command and executes the appropriate social media action."""
    command = command.lower().replace("optimus", "").strip()

    # Only proceed if "instagram" is mentioned
    if "instagram" not in command:
        print("Command does not mention Instagram.")
        return

    # Initialize the automator - this also activates/maximizes the window
    insta = InstagramAutomator("Instagram")
    if not insta.window:
        print("Instagram window not found or couldn't be prepared.")
        return # Stop if the app isn't open/ready

    # Remove "instagram" for easier command parsing
    clean_command = command.replace("instagram", "").strip()
    print(f"Processing Instagram command: '{clean_command}'")

    # --- Action Routing ---
    try:
        if "search for" in clean_command:
            query = clean_command.split("search for", 1)[-1].replace("for me", "").strip()
            if query:
                insta.search_profile(query)
                # Future: Add logic here to select the first result or use image recognition
            else:
                Fast_DF_TTS.speak("Who should I search for?")

        elif "create post" in clean_command or "make post" in clean_command:
             # Example command format: "instagram create post with file C:\path\to\image.jpg and caption My awesome pic"
            try:
                file_path_part = clean_command.split("with file", 1)[1]
                file_path = file_path_part.split("and caption", 1)[0].strip()
                caption = file_path_part.split("and caption", 1)[1].strip()
                # Basic validation
                if not file_path or not caption:
                     raise ValueError("Missing file path or caption")
                insta.create_new_post(file_path, caption)
            except (IndexError, ValueError) as e:
                print(f"Error parsing create post command: {e}")
                Fast_DF_TTS.speak("To create a post, please clearly state 'with file' followed by the full path, 'and caption' followed by your caption.")


        elif "comment on post" in clean_command or "comment" in clean_command:
            # Assumes a post is already open
            comment_text = ""
            if "comment on post" in clean_command:
                 comment_text = clean_command.split("comment on post", 1)[-1].strip()
            elif "comment" in clean_command:
                 comment_text = clean_command.split("comment", 1)[-1].strip()

            if comment_text:
                 insta.comment_on_post(comment_text)
            else:
                 # If just "comment", prompt the user (or wait for input if implemented)
                 Fast_DF_TTS.speak("What would you like to comment?")


        elif "open reels" in clean_command:
            insta.open_reels()

        elif "scroll down" in clean_command:
            insta.scroll_feed('down')
        elif "scroll up" in clean_command:
            insta.scroll_feed('up')

        elif "like post" in clean_command or "like this" in clean_command:
            insta.like_unlike_post() # Double click acts as like/unlike toggle

        elif "go home" in clean_command or "home feed" in clean_command:
            insta.go_home()

        elif "open first post" in clean_command:
             # Assumes user is on a profile page
            insta.open_first_post_on_profile()

        elif "next post" in clean_command:
             # Assumes a post is open
            insta.navigate_post('next')

        elif "previous post" in clean_command:
             # Assumes a post is open
            insta.navigate_post('previous')

        elif "close post" in clean_command or "close this" in clean_command or ("close" == clean_command):
            # Generic close for posts, stories, dialogs
            insta.close_content()

        # Add more commands here as needed following the pattern

        else:
            print(f"Instagram command not recognized: '{clean_command}'")
            Fast_DF_TTS.speak("I'm not sure how to do that in Instagram yet.")

    except Exception as e:
        print(f"An unexpected error occurred in perform_social_action: {e}")
        Fast_DF_TTS.speak("Sorry, something went wrong while trying that Instagram action.")

