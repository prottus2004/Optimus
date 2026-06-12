import webbrowser
import re
import os
import json
import subprocess
import time
from os import getcwd
from TextToSpeech import Fast_DF_TTS
from Automation.Web_Data import websites  

BROWSER_CONFIG = {
    "chrome": {
        "name": "chrome",
        "path": "C:/Program Files/Google/Chrome/Application/chrome.exe"
    },
    "edge": {
        "name": "msedge",
        "path": "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
    },
    "brave": {
        "name": "brave",
        "path": "C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe"
    },
    "firefox": {
        "name": "firefox",
        "path": "C:/Program Files/Mozilla Firefox/firefox.exe"
    }
}

for key, config in BROWSER_CONFIG.items():
    if os.path.exists(config["path"]):
        try:
            webbrowser.register(config["name"], None, webbrowser.BackgroundBrowser(config["path"]))
            print(f"Successfully registered browser: {config['name']}")
        except Exception as e:
            print(f"Could not register browser {config['name']}: {e}")

DEFAULT_BROWSER = "chrome"

def get_dynamic_chrome_profiles():
    """
    Enterprise Upgrade: Dynamically reads the Chrome 'Local State' JSON file 
    to map all actual user profiles on this specific PC.
    """
    profile_map = {
        "main": "Default",
        "default": "Default"
    }
    
    # Path to Chrome's local state database on Windows
    local_state_path = os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Local State")
    
    if os.path.exists(local_state_path):
        try:
            with open(local_state_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                info_cache = data.get('profile', {}).get('info_cache', {})
                
                # Extract the display name and map it to the folder directory (e.g. "Profile 1")
                for dir_name, profile_info in info_cache.items():
                    display_name = profile_info.get('name', '').lower()
                    if display_name:
                        profile_map[display_name] = dir_name
        except Exception as e:
            print(f"Error dynamically reading Chrome profiles: {e}")
            
    return profile_map

def find_websites_in_command(command_text: str):
    """
    Intelligently finds website URLs from a command string using the Web_Data dictionary.
    Returns a list of URLs and a list of found site names.
    """
    urls_to_open = []
    names_found = []
    text_to_search = command_text.lower()

    # Sort keys by length (descending) to match longer names first
    sorted_website_keys = sorted(websites.keys(), key=len, reverse=True)

    for name in sorted_website_keys:
        if name in text_to_search:
            urls_to_open.append(websites[name])
            names_found.append(name.title())
            text_to_search = text_to_search.replace(name, "")

    # Fallback for names not in the dictionary (e.g., "example.com")
    remaining_words = text_to_search.strip().split()
    for word in remaining_words:
        if '.' in word:
            url = f"https://{word}" if not word.startswith('http') else word
            urls_to_open.append(url)
            names_found.append(word)

    return urls_to_open, names_found

def ask_for_chrome_profile(dynamic_profile_map):
    """
    Interactive Voice Menu: Asks the user for their profile or offers options.
    """
    lock_file_path = f"{getcwd()}\\prompt.lock"
    with open(lock_file_path, "w") as f:
        pass

    try:
        Fast_DF_TTS.speak("Which Chrome profile would you like to use? Or say 'options' if you want me to list them.")
        print("Waiting for profile name or 'options' command...")

        with open(f"{getcwd()}\\input.txt", "w") as file:
            file.truncate(0)

        start_time = time.time()
        asked_options = False
        
        while True:
            if time.time() - start_time > 20:
                Fast_DF_TTS.speak("No profile selected. Using the default profile.")
                return "default", "Default"

            current_text = ""
            try:
                with open(f"{getcwd()}\\input.txt", "r") as file:
                    current_text = file.read().lower().strip()
            except Exception:
                time.sleep(0.5)
                continue

            if current_text:
                # Clear the file immediately after reading
                with open(f"{getcwd()}\\input.txt", "w") as f:
                    f.truncate(0)
                    
                if "cancel" in current_text or "never mind" in current_text:
                    Fast_DF_TTS.speak("Okay, cancelling the web launch.")
                    return None, None
                    
                # 1. Check if the user asked to hear the options
                if any(word in current_text for word in ["option", "options", "yes", "list", "what are they"]):
                    if not asked_options:
                        # Extract the dynamic names, filtering out system defaults for cleaner speech
                        unique_names = list(set([name.title() for name in dynamic_profile_map.keys()]))
                        if "Default" in unique_names: unique_names.remove("Default")
                        if "Main" in unique_names: unique_names.remove("Main")
                        
                        display_str = "Main, " + ", ".join(unique_names)
                        Fast_DF_TTS.speak(f"I found the following profiles: {display_str}. Which one would you like to use?")
                        
                        asked_options = True
                        start_time = time.time() # Reset the timer to give them time to answer
                        continue
                
                # 2. Try to match the user's spoken word to our dynamic map
                for display_name, dir_name in dynamic_profile_map.items():
                    if display_name in current_text:
                        return display_name, dir_name
                        
                Fast_DF_TTS.speak(f"I couldn't find a profile named {current_text}. Using the default profile.")
                return "default", "Default"
                
            time.sleep(0.5)
    finally:
        if os.path.exists(lock_file_path):
            os.remove(lock_file_path)

def openweb(command: str):
    command_lower = command.lower()
    
    # 1. Determine the target browser
    browser_keywords = {"chrome": "chrome", "google chrome": "chrome", "edge": "edge", "microsoft edge": "edge", "brave": "brave", "firefox": "firefox"}
    target_browser_key = next((key for keyword, key in browser_keywords.items() if keyword in command_lower), DEFAULT_BROWSER)
    
    # 2. Dynamically map Chrome Profiles if Chrome is selected
    dynamic_profile_map = {}
    if target_browser_key == 'chrome':
        dynamic_profile_map = get_dynamic_chrome_profiles()
    
    # 3. Clean the command to isolate website names
    noise_words = ["open", "website", "websites", "named", "on", "in", "and", "the", "browser", "profile"]
    all_keywords_to_remove = noise_words + list(browser_keywords.keys()) + list(dynamic_profile_map.keys())
    
    clean_command = command_lower
    for keyword in all_keywords_to_remove:
        clean_command = re.sub(r'\b' + re.escape(keyword) + r'\b', '', clean_command)
    clean_command = clean_command.strip()
    
    # 4. Find URLs and Names using the data map
    urls_to_open, names_found = find_websites_in_command(clean_command)

    # 5. Check if the browser exists
    browser_path = BROWSER_CONFIG.get(target_browser_key, {}).get("path")
    if not browser_path or not os.path.exists(browser_path):
        Fast_DF_TTS.speak(f"Sorry, I can't find the {target_browser_key} browser on your system.")
        return

    args = [browser_path]
    profile_display_name = ""

    # 6. Profile Handling Logic
    if target_browser_key == 'chrome':
        selected_profile_dir = None
        profile_keyword_found = None
        
        # Did the user already mention a profile in their original command?
        for keyword, profile_dir in dynamic_profile_map.items():
            if re.search(r'\b' + re.escape(keyword) + r'\b', command_lower):
                selected_profile_dir = profile_dir
                profile_keyword_found = keyword
                break
        
        # If no profile was detected, trigger the interactive Voice Menu
        if not selected_profile_dir and urls_to_open:
            profile_keyword_found, selected_profile_dir = ask_for_chrome_profile(dynamic_profile_map)
            if profile_keyword_found is None: return # User cancelled the action
        
        selected_profile_dir = selected_profile_dir or "Default"
        profile_keyword_found = profile_keyword_found or "default"
        profile_display_name = f" in your {profile_keyword_found.title()} profile"
        args.append(f'--profile-directory={selected_profile_dir}')

    # 7. Execute the OS Command
    if urls_to_open:
        sites_str = ' and '.join(names_found)
        Fast_DF_TTS.speak(f"Opening {sites_str}{profile_display_name}.")
        args.extend(urls_to_open)
        subprocess.Popen(args)
    else:
        Fast_DF_TTS.speak(f"Opening {target_browser_key}{profile_display_name}.")
        subprocess.Popen(args)