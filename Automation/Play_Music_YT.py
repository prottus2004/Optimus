# Optimus2(Intelligent)/Automation/Play_Music_YT.py
import pywhatkit as pw
from spotipy.oauth2 import SpotifyClientCredentials
import spotipy
import pygetwindow as gw
import pyautogui as gui
import time
import urllib.parse
import psutil
import win32gui
import win32process
import subprocess
import os
import requests # New import for fetching video ID
import re 
import webbrowser
# --- Import Config and Helper from Web_Open ---
try:
    from Automation.Web_Open import BROWSER_CONFIG, get_dynamic_chrome_profiles, ask_for_chrome_profile
except ImportError:
    print("Could not import browser config from Web_Open. Using defaults.")
    BROWSER_CONFIG = {} 

    def get_dynamic_chrome_profiles():
        return {"main": "Default", "default": "Default"}

    def ask_for_chrome_profile(dynamic_profile_map):
        return "default", "Default"

from Automation.sfy_running import close_spotify_after_playpause
from TextToSpeech import Fast_DF_TTS


def ensure_autoplay_watch_url(url: str):
    """Normalizes YouTube links for consistent browser launch behavior."""
    if not url:
        return url

    try:
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower()

        # Convert youtu.be/<id> into standard watch URL for predictable query params.
        if "youtu.be" in netloc:
            video_id = parsed.path.lstrip("/")
            if video_id:
                parsed = urllib.parse.urlparse(f"https://www.youtube.com/watch?v={video_id}")

        query = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/watch":
            query.setdefault("rel", ["0"])

        updated_query = urllib.parse.urlencode(query, doseq=True)
        return urllib.parse.urlunparse((
            parsed.scheme or "https",
            parsed.netloc or "www.youtube.com",
            parsed.path,
            parsed.params,
            updated_query,
            parsed.fragment,
        ))
    except Exception:
        return url


def trigger_youtube_playback_after_launch(wait_timeout: float = 12.0):
    """Finds the opened YouTube tab/window and clicks the player to start playback."""
    deadline = time.time() + wait_timeout

    while time.time() < deadline:
        target_window = None
        active_win = gw.getActiveWindow()

        if active_win and "youtube" in (active_win.title or "").lower():
            target_window = active_win
        else:
            for win in gw.getAllWindows():
                if win.visible and "youtube" in (win.title or "").lower():
                    target_window = win
                    break

        if target_window:
            try:
                if target_window.isMinimized:
                    target_window.restore()
                    time.sleep(0.25)

                target_window.activate()
                time.sleep(0.45)

                # Click safely inside the left player area rather than full-window center.
                click_x = target_window.left + int(target_window.width * 0.35)
                click_y = target_window.top + int(target_window.height * 0.42)
                gui.click(click_x, click_y)
                print("Triggered YouTube playback with player click.")
                return True
            except Exception as e:
                print(f"Failed to trigger YouTube playback click: {e}")

        time.sleep(0.4)

    print("Could not find an active YouTube window to trigger playback.")
    return False

def close_existing_youtube_tabs():
    """Attempts to pause media by activating any known browser and sending 'playpause'."""
    print("Attempting to pause media in active browser windows...")
    browser_processes = ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"]
    activated_browser = False
    try:
        active_win = gw.getActiveWindow()
        if active_win:
             try:
                 pid = win32process.GetWindowThreadProcessId(active_win._hWnd)[1]
                 process = psutil.Process(pid)
                 if process.name().lower() in browser_processes:
                      print(f"Active window '{active_win.title}' is a browser. Sending playpause.")
                      gui.press('playpause')
                      time.sleep(0.5)
                      activated_browser = True 
             except Exception:
                 pass 

        if not activated_browser:
            all_windows = gw.getAllWindows()
            for win in all_windows:
                 if win.visible and not win.isMinimized:
                      try:
                          pid = win32process.GetWindowThreadProcessId(win._hWnd)[1]
                          process = psutil.Process(pid)
                          if process.name().lower() in browser_processes:
                               print(f"Found browser window '{win.title}'. Activating and sending playpause.")
                               win.activate()
                               time.sleep(0.4)
                               current_active = gw.getActiveWindow()
                               if current_active and current_active._hWnd == win._hWnd:
                                   gui.press('playpause')
                                   time.sleep(0.5)
                                   activated_browser = True
                                   break 
                      except Exception:
                          continue 

        if not activated_browser:
            print("No active/visible browser window found to send pause key to. Sending globally.")
            gui.press('playpause')
            time.sleep(0.5)

        print("Finished attempt to pause media.")
        return True

    except Exception as e:
        print(f"An error occurred while trying to pause media: {e}")
        return False

def get_youtube_watch_url(query: str):
    """
    Searches YouTube for the query and returns the direct WATCH URL 
    of the first video result. Returns None if not found.
    """
    try:
        # Search URL
        search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        
        # Headers to mimic a browser so YouTube returns valid HTML
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        response = requests.get(
            search_url,
            headers=headers,
            cookies={"CONSENT": "YES+1"},
            timeout=10,
        )
        response.raise_for_status()
        
        # Prefer explicit video-render entries for better relevance.
        video_ids = re.findall(r"videoRenderer\":\{\"videoId\":\"([a-zA-Z0-9_-]{11})\"", response.text)
        if not video_ids:
            video_ids = re.findall(r"watchEndpoint\":\{\"videoId\":\"([a-zA-Z0-9_-]{11})\"", response.text)
        if not video_ids:
            video_ids = re.findall(r"\"videoId\":\"([a-zA-Z0-9_-]{11})\"", response.text)
        
        if video_ids:
            # The first ID is usually the top result
            first_id = video_ids[0]
            return ensure_autoplay_watch_url(f"https://www.youtube.com/watch?v={first_id}")
        else:
            print("Could not find video ID in search results.")
            return None
            
    except Exception as e:
        print(f"Error fetching YouTube video ID: {e}")
        return None


def resolve_youtube_target_url(video_query: str):
    """Resolves the most reliable playable YouTube URL for a query."""
    watch_url = get_youtube_watch_url(video_query)
    if watch_url:
        print(f"Found video URL: {watch_url}")
        return watch_url

    # Secondary fallback: reuse pywhatkit's result parsing but keep browser launching here.
    try:
        pw_url = pw.playonyt(video_query, open_video=False)
        if pw_url:
            resolved = ensure_autoplay_watch_url(pw_url)
            print(f"Using pywhatkit-resolved URL: {resolved}")
            return resolved
    except Exception as e:
        print(f"pywhatkit URL fallback failed: {e}")

    # Final fallback: search page (might require one extra click by user).
    encoded_query = urllib.parse.quote(video_query)
    return f"https://www.youtube.com/results?search_query={encoded_query}&sp=EgIQAQ%253D%253D"

def play_music_on_youtube(track_name, artist_name=None, movie_name=None): 
    """
    Constructs a query and plays it. 
    """
    youtube_query_parts = [track_name]
    if artist_name:
        youtube_query_parts.append(artist_name)
    if movie_name and movie_name != artist_name:
        youtube_query_parts.append(movie_name)
    
    youtube_query = " ".join(youtube_query_parts).strip()
    play_youtube_query(youtube_query) 

def play_youtube_query(video_query: str):
    """
    Plays a raw query on YouTube with Smart Browser Fallback.
    Priority: Brave -> Chrome (Ask Profile) -> Edge -> Default System Browser.
    """
    print(f"--- Smart YouTube Playback: {video_query} ---")
    
    close_spotify_after_playpause()
    close_existing_youtube_tabs()
    time.sleep(0.5)

    target_url = resolve_youtube_target_url(video_query)

    def open_and_trigger_play(open_args=None, use_webbrowser=False):
        if use_webbrowser:
            webbrowser.open(target_url)
        else:
            subprocess.Popen(open_args)

        # Give page a moment to become active before forcing a single play click.
        time.sleep(2.2)
        trigger_youtube_playback_after_launch()

    try:
        # --- PRIORITY 1: BRAVE ---
        brave_path = BROWSER_CONFIG.get("brave", {}).get("path")
        if brave_path and os.path.exists(brave_path):
            print("Brave browser found. Opening YouTube on Brave...")
            open_and_trigger_play([brave_path, target_url])
            return f"Opening {video_query} on Brave."

        # --- PRIORITY 2: CHROME (With Profile Selection) ---
        chrome_path = BROWSER_CONFIG.get("chrome", {}).get("path")
        if chrome_path and os.path.exists(chrome_path):
            print("Brave not found. Falling back to Chrome...")
            
            dynamic_profile_map = get_dynamic_chrome_profiles()
            profile_name, profile_directory = ask_for_chrome_profile(dynamic_profile_map)
            
            if profile_name is None:
                return "Youtube playback cancelled."
            
            profile_name = profile_name or "default"
            profile_directory = profile_directory or "Default"

            print(f"Opening Chrome with profile: {profile_directory}")
            open_and_trigger_play([chrome_path, f'--profile-directory={profile_directory}', target_url])
            return f"Opening {video_query} on Chrome ({profile_name} profile)."

        # --- PRIORITY 3: EDGE ---
        edge_path = BROWSER_CONFIG.get("edge", {}).get("path")
        if edge_path and os.path.exists(edge_path):
            print("Brave and Chrome not found. Falling back to Edge...")
            open_and_trigger_play([edge_path, target_url])
            return f"Opening {video_query} on Edge."

        # --- PRIORITY 4: SYSTEM DEFAULT ---
        print("No specific browsers found. Using system default.")
        open_and_trigger_play(use_webbrowser=True)
        return f"Okay, playing {video_query} on YouTube."

    except Exception as e:
        print(f"Error in smart browser selection: {e}")
        try:
            pw.playonyt(video_query) # Last resort
            return f"Attempting fallback play for {video_query}."
        except:
            return f"Sorry, I couldn't play the video."

def find_song(song_request):
    """
    Finds a song, trying for an exact match on Spotify first, then YouTube.
    """
    close_spotify_after_playpause()

    try:
        sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
            client_id='f1261aacabb543288d86f29da482b1fc',
            client_secret='05ae02bd361141f1bbf4a8178d8469db'
        ))
        results = sp.search(q=song_request, type='track', limit=5)

        for item in results['tracks']['items']:
            if item['name'].lower() == song_request.lower():
                print(f"Exact match found on Spotify: {item['name']}")
                close_existing_youtube_tabs()
                return item['uri'], item['external_urls']['spotify']

        print("No exact match found on Spotify. Attempting to play on YouTube...")
        play_music_on_youtube(song_request) 
        print(f"Successfully initiated playback for '{song_request}' on YouTube.")
        return "YOUTUBE_SUCCESS", None 

    except Exception as e:
        print(f"Could not play on YouTube. Error: {e}")
        print("Reverting to Spotify fallback.")
        close_existing_youtube_tabs()
        
        try:
            if 'results' in locals() and results['tracks']['items']:
                fallback_track = results['tracks']['items'][0]
                print(f"Playing Spotify fallback: {fallback_track['name']}")
                return fallback_track['uri'], fallback_track['external_urls']['spotify']
        except:
            pass
            
        print(f"Could not find '{song_request}' on either platform.")
        return None, None