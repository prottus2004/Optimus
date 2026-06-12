import os
import time
import webbrowser
import pyautogui as ui # Note: pyautogui wasn't used in the original, keeping import just in case
from spotipy.oauth2 import SpotifyClientCredentials
import spotipy
import pygetwindow as gw
from Automation.Play_Music_YT import play_music_on_youtube
from fuzzywuzzy import fuzz
from TextToSpeech import Fast_DF_TTS
import pyautogui
from Automation.sfy_running import close_spotify_after_playpause


# --- Configuration ---
SPOTIPY_CLIENT_ID = os.getenv('SPOTIPY_CLIENT_ID', 'f1261aacabb543288d86f29da482b1fc') # Use environment variables or keep defaults
SPOTIPY_CLIENT_SECRET = os.getenv('SPOTIPY_CLIENT_SECRET', '05ae02bd361141f1bbf4a8178d8469db')
SIMILARITY_THRESHOLD = 80 # Score out of 100 for a match to be considered good enough

# (is_spotify_installed function is unchanged)
def is_spotify_installed():
    """Checks if Spotify seems to be installed via Windows Registry."""
    try:
        import winreg
        # Check for the Spotify URL protocol handler registration
        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "spotify")
        return True
    except FileNotFoundError:
        # Key not found means it's likely not installed or registered correctly
        return False
    except Exception as e:
        # Catch other potential errors (like permission issues)
        print(f"Error checking Spotify installation: {e}")
        return False

def get_best_spotify_match(track_name, artist_name=None, movie_name=None): # <-- ADD movie_name
    """
    Searches Spotify and returns the best match based on fuzzy logic.
    If artist_name or movie_name is provided, it *requires* a decent match on them.
    Returns (track_uri, track_url, track_display_name) or (None, None, None).
    """
    if not SPOTIPY_CLIENT_ID or not SPOTIPY_CLIENT_SECRET:
         print("Error: Spotify Client ID or Secret not configured.")
         return None, None, None

    try:
        sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
            client_id=SPOTIPY_CLIENT_ID,
            client_secret=SPOTIPY_CLIENT_SECRET
        ))

        # --- Stage 1: Search Spotify (NEW LOGIC) ---
        query = f'track:"{track_name}"'
        if artist_name:
            query += f' artist:"{artist_name}"'
        if movie_name:
            # Use movie name to search the "album" field
            query += f' album:"{movie_name}"'

        print(f"Spotify Query (Attempt 1): {query}")
        results = sp.search(q=query, type='track', limit=5)

        # Fallback: Broaden search if specific query fails
        if not results or not results['tracks']['items']:
            broad_query_parts = [track_name]
            if artist_name:
                broad_query_parts.append(artist_name)
            if movie_name and movie_name != artist_name: # Avoid duplicate
                broad_query_parts.append(movie_name)
            
            query = " ".join(broad_query_parts)
            print(f"Specific search failed. Broadening (Attempt 2): {query}")
            results = sp.search(q=query, type='track', limit=10) # Get more results

        if not results or not results['tracks']['items']:
            print(f"No Spotify results found for query: '{query}'")
            return None, None, None # No results at all

        # --- Stage 2: Evaluate Matches ---
        best_match = None
        highest_score = -1

        request_track_lower = track_name.lower()
        request_artist_lower = artist_name.lower() if artist_name else None
        request_movie_lower = movie_name.lower() if movie_name else None

        for item in results['tracks']['items']:
            spotify_track_name = item['name']
            spotify_track_lower = spotify_track_name.lower()
            spotify_album_name = item['album']['name'] if item.get('album') else ""
            spotify_album_lower = spotify_album_name.lower()

            # Calculate similarity scores
            combined_track_score = (fuzz.ratio(request_track_lower, spotify_track_lower) + 
                                      fuzz.token_set_ratio(request_track_lower, spotify_track_lower)) / 2

            # --- MODIFICATION: Check ALL artists, not just the first one ---
            artist_score = 0.0
            # Use the first artist for display, but check all for matching
            spotify_artist_display_name = item['artists'][0]['name'] if item['artists'] else "Unknown Artist"
            
            if request_artist_lower and item['artists']:
                all_artist_names = [a['name'].lower() for a in item['artists']]
                best_artist_score = 0
                
                # Loop through all artists (e.g., "Jeet Gannguli", "Arijit Singh")
                for spotify_artist_lower in all_artist_names:
                    current_score = (fuzz.ratio(request_artist_lower, spotify_artist_lower) + 
                                     fuzz.partial_ratio(request_artist_lower, spotify_artist_lower)) / 2
                    if current_score > best_artist_score:
                        best_artist_score = current_score
                
                artist_score = best_artist_score # Use the best score found
            
            elif not request_artist_lower:
                # If no artist was requested, don't penalize for it
                artist_score = 100.0 # Or 0.0, but weighting handles this
                pass
            # --- END MODIFICATION ---
            
            album_score = 0.0
            if request_movie_lower and spotify_album_lower:
                album_score = (fuzz.ratio(request_movie_lower, spotify_album_lower) +
                                 fuzz.token_set_ratio(request_movie_lower, spotify_album_lower)) / 2

            # --- Calculate Final Score (NEW LOGIC) ---
            final_score = 0.0
            if request_artist_lower and request_movie_lower:
                # Case: Song, Artist, Movie (e.g., "Muskurane by Arijit from Citylights")
                final_score = (combined_track_score * 0.5) + (artist_score * 0.25) + (album_score * 0.25)
            elif request_artist_lower:
                # Case: Song, Artist (e.g., "Muskurane by Arijit")
                final_score = (combined_track_score * 0.6) + (artist_score * 0.4)
            elif request_movie_lower:
                # Case: Song, Movie (e.g., "Saiyaara from Saiyaara")
                final_score = (combined_track_score * 0.6) + (album_score * 0.4)
            else:
                # Case: Just Song
                final_score = combined_track_score

            # --- MODIFICATION: Use the display name variable ---
            print(f"  Candidate: '{spotify_track_name}' by '{spotify_artist_display_name}' (Album: '{spotify_album_name}') | Score: {final_score:.1f} (T:{combined_track_score:.1f}, A:{artist_score:.1f}, M:{album_score:.1f})")

            # This check is now simplified and universal.
            if final_score > highest_score:
                highest_score = final_score
                best_match = item

            # Check for exact match (override)
            if combined_track_score > 98:
                 if request_artist_lower and artist_score > 90:
                     print(" -> Prioritizing exact track/artist match.")
                     highest_score = 100.0 # Force override to 100
                     best_match = item
                     break
                 if request_movie_lower and album_score > 90:
                     print(" -> Prioritizing exact track/album match.")
                     highest_score = 100.0 # Force override to 100
                     best_match = item
                     break
                 if not request_artist_lower and not request_movie_lower:
                     print(" -> Prioritizing exact track match.")
                     highest_score = 100.0 # Force override to 100
                     best_match = item
                     break

        # --- Stage 3: Decision ---
        if best_match and highest_score >= SIMILARITY_THRESHOLD:
            match_name = best_match['name']
            # --- MODIFICATION: Use the first artist for final display ---
            match_artist = best_match['artists'][0]['name'] if best_match['artists'] else "Unknown Artist"
            display_name = f"{match_name} by {match_artist}"
            print(f"Selected Spotify match: '{display_name}' (Score: {highest_score:.1f} >= Threshold: {SIMILARITY_THRESHOLD})")
            return best_match['uri'], best_match['external_urls']['spotify'], display_name
        else:
            if best_match:
                 match_name = best_match['name']
                 match_artist = best_match['artists'][0]['name'] if best_match['artists'] else "Unknown Artist"
                 print(f"Best Spotify match '{match_name} by {match_artist}' (Score: {highest_score:.1f}) did not meet threshold or criteria.")
            else:
                print("Could not determine a best match from Spotify results.")
            return None, None, None

    except spotipy.exceptions.SpotifyException as e:
        print(f"Spotify API error: {e}")
        if e.http_status == 401:
             print("  -> Check your Spotify Client ID and Secret.")
        return None, None, None
    except Exception as e:
        print(f"An unexpected error occurred during Spotify search: {e}")
        return None, None, None
# (The play_music function is unchanged as the logic fix was in get_best_spotify_match)
def play_music(track_name, artist_name=None, movie_name=None):
    """
    Robustly plays music: Uses get_best_spotify_match with artist info.
    Falls back to YouTube if necessary.
    Returns tuple: (success_flag, display_name_or_None)
    success_flag can be True (Spotify), "YOUTUBE_SUCCESS", or False
    """
    print(f"Attempting to play '{track_name}'{f' by {artist_name}' if artist_name else ''}{f' from {movie_name}' if movie_name else ''}")

    track_uri, track_url, track_display_name = get_best_spotify_match(track_name, artist_name, movie_name)

    if track_uri:
        print(f"Playing '{track_display_name}' on Spotify...")
        try:
            print("Stopping any existing media...")
            pyautogui.press('stop')
            time.sleep(0.5)

            if is_spotify_installed():
                print("Spotify app found. Sending play command via URI...")
                webbrowser.open(track_uri + ":play")
            else:
                print("Spotify app not found. Opening track in web browser...")
                webbrowser.open(track_url if track_url else f"http://googleusercontent.com/spotify.com/3{track_name}")

            # --- FIX: Return tuple for Spotify success ---
            return True, track_display_name

        except Exception as e:
            print(f"An error occurred while trying to play on Spotify: {e}")
            # Fall through to YouTube attempt

    # --- Fallback to YouTube ---
    print("Could not find a suitable match on Spotify or failed to play.")
    print(f"Attempting to play '{track_name}' on YouTube as fallback...")
    try:
        close_spotify_after_playpause() # Ensure Spotify stops before YouTube starts
        youtube_query = f"{track_name} {artist_name if artist_name else ''}".strip()
        play_music_on_youtube(track_name, artist_name)
        print(f"Successfully initiated playback for '{youtube_query}' on YouTube.")
        # --- FIX: Return tuple for YouTube fallback success ---
        return "YOUTUBE_SUCCESS", youtube_query
    except Exception as e:
        print(f"Could not play on YouTube either. Error: {e}")
        # --- FIX: Return tuple for failure ---
        return False, None