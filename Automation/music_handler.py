import re
import time
from TextToSpeech import Fast_DF_TTS
from Automation.Play_Music_YT import play_music_on_youtube
from Automation.playmusic_Sfy import play_music


def _clean_music_text(text: str):
    """Removes filler words and normalizes whitespace in spoken song text."""
    if not text:
        return ""
    cleaned = re.sub(r"\b(the song|song|music)\b", " ", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_song_request(song_request: str):
    """Parses track/artist/movie from common spoken music command formats."""
    request = re.sub(r"\s+", " ", song_request).strip()
    track_name = request
    artist_name = None
    movie_name = None

    patterns = [
        r"^(?P<track>.+?)\s+by\s+(?P<artist>.+?)\s+from(?:\s+movie)?\s+(?P<movie>.+)$",
        r"^(?P<track>.+?)\s+from(?:\s+movie)?\s+(?P<movie>.+?)\s+by\s+(?P<artist>.+)$",
        r"^(?P<track>.+?)\s+by\s+(?P<artist>.+)$",
        r"^(?P<track>.+?)\s+from(?:\s+movie)?\s+(?P<movie>.+)$",
    ]

    for pattern in patterns:
        match = re.match(pattern, request, flags=re.IGNORECASE)
        if match:
            track_name = match.group("track").strip()
            artist_name = match.groupdict().get("artist")
            movie_name = match.groupdict().get("movie")
            artist_name = artist_name.strip() if artist_name else None
            movie_name = movie_name.strip() if movie_name else None
            break

    if not artist_name and not movie_name:
        # Keep only meaningful words when user gives simple requests like "play the song ..."
        noise_words = {"the", "song", "music"}
        track_name = " ".join(word for word in request.split() if word.lower() not in noise_words)

    return _clean_music_text(track_name), artist_name, movie_name

def handle_music_playback(cmd, clear_file):
    """
    Handles all music playback routing, parsing, and execution.
    """
    song_request = re.sub(r"^\s*play\s+", "", cmd, flags=re.IGNORECASE).strip()
    platform_name = "Spotify" # Default platform
    target_platform_specified = False

    if " on spotify" in song_request:
        platform_name = "Spotify"
        song_request = song_request.replace(" on spotify", "").strip()
        target_platform_specified = True
    elif " on youtube" in song_request:
        platform_name = "YouTube"
        song_request = song_request.replace(" on youtube", "").strip()
        target_platform_specified = True

    track_name, artist_name, movie_name = _parse_song_request(song_request)

    if track_name:
        # --- Corrected Display Name ---
        display_name = f"'{track_name}'"
        if artist_name and artist_name != movie_name: # Only add "by" if artist is not the movie
            display_name += f" by '{artist_name}'"
        if movie_name:
                display_name += f" from '{movie_name}'"
        
        print(f"Playing {display_name} on {platform_name}...")
        Fast_DF_TTS.speak(f"Sure, playing {display_name} on {platform_name}.")

        if platform_name == "YouTube":
            play_music_on_youtube(track_name, artist_name, movie_name) # Pass all info
            clear_file()
        else: # Default is Spotify (with YouTube fallback)
            try:
                # --- MODIFIED CALL: Pass all three args ---
                song_found_flag, returned_display_name = play_music(track_name, artist_name, movie_name)

                # Check the success flag
                if song_found_flag == True: # Spotify success
                        print(f"Spotify playback initiated for {returned_display_name}")
                elif song_found_flag == "YOUTUBE_SUCCESS": # YouTube fallback success
                    print(f"YouTube fallback initiated for {returned_display_name}")
                    if not target_platform_specified:
                        Fast_DF_TTS.speak(f"Sorry, I couldn't find a good match on Spotify. Playing {returned_display_name} on YouTube instead.")
                else: # False - Failed on both
                    if not target_platform_specified:
                            Fast_DF_TTS.speak(f"Sorry, I couldn't find {display_name} on Spotify or YouTube.")
                    else:
                            Fast_DF_TTS.speak(f"Sorry, I couldn't find {display_name} on Spotify.")

                clear_file()
            except TypeError as e:
                    print(f"!!! TypeError during play_music call: {e}. Check play_music return value. !!!")
                    Fast_DF_TTS.speak("Sorry, there was an issue handling the music request.")
                    clear_file()
            except Exception as e:
                print(f"An error occurred calling play_music: {e}")
                Fast_DF_TTS.speak("Sorry, I encountered an error trying to play the music.")
                clear_file()

    else:
            # Logic for asking the user what song to play
            Fast_DF_TTS.speak(f"Sure, which song would you like to play on {platform_name}?")
            clear_file()
            output_text = ""
            start_time_ask = time.time()
            while time.time() - start_time_ask < 20:
                with open("input.txt", "r") as file:
                    input_text = file.read().lower().strip()
                if input_text and input_text != output_text:
                    output_text = input_text
                    clear_file()

                    if "don't want" in output_text or "do not want" in output_text or "cancel" in output_text:
                        Fast_DF_TTS.speak("Okay, cancelling the request.")
                        break

                    follow_up_track, follow_up_artist, follow_up_movie = _parse_song_request(output_text)

                    follow_up_display = f"'{follow_up_track}'"
                    if follow_up_artist and follow_up_artist != follow_up_movie:
                        follow_up_display += f" by '{follow_up_artist}'"
                    if follow_up_movie:
                        follow_up_display += f" from '{follow_up_movie}'"

                    print(f"Playing {follow_up_display} on {platform_name}...")
                    Fast_DF_TTS.speak(f"Playing the song {follow_up_display} on {platform_name}")

                    if platform_name == "YouTube":
                        play_music_on_youtube(follow_up_track, follow_up_artist, follow_up_movie)
                    else: # Spotify default
                        song_found_flag, returned_display_name = play_music(follow_up_track, follow_up_artist, follow_up_movie)
                        if not song_found_flag or song_found_flag == "YOUTUBE_SUCCESS":
                            if not target_platform_specified:
                                Fast_DF_TTS.speak(f"Sorry, I couldn't find that on Spotify. Playing on YouTube instead.")
                    break
                time.sleep(0.5)
            else:
                Fast_DF_TTS.speak("Didn't get a song name. Cancelling request.")