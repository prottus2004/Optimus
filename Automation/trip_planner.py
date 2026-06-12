import os
import re
import time
import json
import datetime
import subprocess
import urllib.parse
import pygame
from os import getcwd, path

from TextToSpeech import Fast_DF_TTS
from Automation.nim_integration import get_silent_nim_response
from Automation.transport_booking import execute_transport_booking


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def extract_json_safely(text: str):
    """Robustly extracts the first JSON object from any LLM response."""
    try:
        start = text.find('{')
        end   = text.rfind('}') + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
    except Exception:
        pass
    return None


def clean_trip_entity(field_type: str, user_input: str) -> str:
    """
    Strips STT echo artifacts from a voice response via a silent LLM call.
    E.g. 'for example 5 star budget or boutique I prefer budget' -> 'budget'
    """
    prompt = (
        f'Extract ONLY the user\'s actual chosen {field_type} from: "{user_input}".\n'
        'RULES:\n'
        '1. The text may echo the AI question — IGNORE those echoed options.\n'
        '2. Find what the user ACTUALLY said they prefer.\n'
        '3. Output ONLY a valid JSON object with key "value". No sentences.\n'
        'Example: {"value": "budget"}'
    )
    response = get_silent_nim_response(prompt)
    parsed   = extract_json_safely(response)
    if parsed and "value" in parsed:
        return str(parsed["value"]).strip()
    match = re.search(r'"value"\s*:\s*"([^"]+)"', response)
    if match:
        return match.group(1).strip()
    return user_input.strip()


# Questions Optimus asks during trip planning — used to reject STT echo.
# When Optimus speaks a question, the mic picks it up and writes it to input.txt.
# We must detect and discard these echo artifacts before treating text as user input.
_OPTIMUS_QUESTION_ECHOES = [
    # Full question phrases (Optimus speaking)
    "where would you like to go",
    "what is your arrival date",
    "what is your departure or return date",
    "what is your return date",
    "what kind of hotels do you prefer",
    "what are your food preferences",
    "will you be traveling by flight",
    "would you like me to",
    "initializing advanced trip planner",
    "details confirmed",
    "planning your",
    # Option lists read aloud by Optimus (the user echoes the menu back)
    "for example: 5-star",
    "for example: strictly vegetarian",
    "for example strictly vegetarian local cuisine",
    "5-star, budget, or boutique",
    "flight, train, bus, or car",
    "strictly vegetarian, local cuisine, or no restrictions",
]

def _is_echo(text: str) -> bool:
    """Returns True if the text looks like Optimus echoing its own spoken question."""
    t = text.lower().strip()
    # Reject if it contains any of the known question fragments
    for fragment in _OPTIMUS_QUESTION_ECHOES:
        if fragment in t:
            return True
    # Reject if completely empty or just punctuation/noise
    if len(t.replace(" ","")) < 3:
        return True
    return False


def listen_for_input(timeout: int = 20) -> str:
    """
    Polls input.txt for new voice input.
    - Waits for TTS audio to finish PLUS a 2.5s echo buffer.
    - Actively filters out STT echoes of Optimus's own questions.
    - Creates prompt.lock so co_brain.py pauses the main poller.
    """
    input_file_path = f"{getcwd()}\\input.txt"
    lock_file_path  = f"{getcwd()}\\prompt.lock"

    # Step 1: Wait for current TTS to fully finish
    try:
        if pygame.mixer.get_init():
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
    except Exception:
        pass

    # Step 2: Wait for room echo to decay (speaker voice bouncing off walls
    # and being picked up by the microphone as STT input)
    time.sleep(2.5)

    # Step 3: Clear any echo that landed in the file during TTS playback
    with open(input_file_path, "w", encoding="utf-8") as f:
        pass

    last_read  = ""
    start_time = time.time()
    consecutive_echoes = 0

    try:
        with open(lock_file_path, "w") as f:
            pass

        while True:
            if time.time() - start_time > timeout:
                return None

            try:
                with open(input_file_path, "r", encoding="utf-8") as f:
                    current = f.read().lower().strip()

                if current and current != last_read:
                    last_read = current
                    # Clear immediately so we don't re-read
                    with open(input_file_path, "w", encoding="utf-8") as f:
                        pass

                    if _is_echo(current):
                        consecutive_echoes += 1
                        print(f"[TripPlanner] Echo rejected ({consecutive_echoes}x): '{current[:60]}'")
                        # If we keep getting echoes, extend the wait
                        if consecutive_echoes <= 3:
                            time.sleep(1.0)
                        continue

                    # Valid user input
                    print(f"[TripPlanner] User answered: '{current}'")
                    return current

            except Exception:
                pass

            time.sleep(0.4)
    finally:
        if os.path.exists(lock_file_path):
            try:
                os.remove(lock_file_path)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Geography helper
# ---------------------------------------------------------------------------

def check_international(destination: str) -> bool:
    """Returns True if destination requires a flight from India."""
    prompt = (
        f"Is '{destination}' an international destination requiring a flight from India? "
        "Reply ONLY with 'YES' or 'NO'."
    )
    return "YES" in get_silent_nim_response(prompt).strip().upper()


# ---------------------------------------------------------------------------
# Initial extraction from user's command
# ---------------------------------------------------------------------------

def extract_initial_details(command: str) -> dict:
    """
    Uses LLM to extract all travel fields present in the user's first command.
    Missing fields are null. Returns a standardized dict.
    """
    prompt = (
        f'Analyze this travel request: "{command}"\n'
        'Extract into strict JSON with EXACTLY these keys: '
        '"destination", "days", "travel_mode", "arrival_date", "return_date", '
        '"hotel_pref", "food_pref".\n'
        'RULES:\n'
        '1. Missing details MUST be null — never guess.\n'
        '2. Extract dates as plain English strings e.g. "March 29 2026".\n'
        '3. Set "days" ONLY if user explicitly stated a day count.\n'
        '4. Return ONLY raw JSON. No markdown, no explanation.'
    )
    raw  = get_silent_nim_response(prompt)
    data = extract_json_safely(raw)

    blank = {
        "destination": None, "days": None, "travel_mode": None,
        "arrival_date": None, "return_date": None,
        "hotel_pref": None,  "food_pref": None
    }
    if data:
        # Accept legacy key names from old code
        if "arrival_time" in data and "arrival_date" not in data:
            data["arrival_date"] = data.pop("arrival_time")
        if "return_time" in data and "return_date" not in data:
            data["return_date"] = data.pop("return_time")
        blank.update({k: v for k, v in data.items() if k in blank})
        return blank

    return blank


# ---------------------------------------------------------------------------
# Pure-Python date parser — THE CORE FIX
# ---------------------------------------------------------------------------

_MONTH_MAP = {
    "january":1,  "february":2, "march":3,    "april":4,
    "may":5,      "june":6,     "july":7,     "august":8,
    "september":9,"october":10, "november":11,"december":12,
    "jan":1, "feb":2, "mar":3, "apr":4,
    "jun":6, "jul":7, "aug":8, "sep":9, "oct":10, "nov":11, "dec":12
}

def _parse_date_string(date_str: str):
    """
    Converts any human date string to datetime.date.
    Handles all formats a user might say or the LLM might return:
      '29th of March 2026', 'March 29 2026', '29 March 2026',
      '2026-03-29', '29/03/2026', 'march 29, 2026' etc.
    Pure Python — zero LLM calls, zero failure modes.
    Returns datetime.date or None.
    """
    if not date_str:
        return None

    s = str(date_str).lower().strip()

    # Try ISO directly
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        pass

    # Strip ordinal suffixes: 29th -> 29, 1st -> 1
    s = re.sub(r'(\d+)(st|nd|rd|th)\b', r'\1', s)
    # Remove "of" connectors: "29 of march" -> "29 march"
    s = s.replace(" of ", " ").replace(",", " ").strip()
    # Collapse multiple spaces
    s = re.sub(r'\s+', ' ', s)

    for fmt in (
        "%B %d %Y", "%d %B %Y", "%b %d %Y", "%d %b %Y",
        "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y",
    ):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass

    # Token-based fallback
    tokens = s.split()
    day = month = year = None
    for token in tokens:
        if token.isdigit():
            val = int(token)
            if 1000 <= val <= 9999:
                year = val
            elif 1 <= val <= 31 and day is None:
                day = val
        elif token in _MONTH_MAP:
            month = _MONTH_MAP[token]

    if day and month and year:
        try:
            return datetime.date(year, month, day)
        except ValueError:
            pass

    return None


# ---------------------------------------------------------------------------
# Date math validation — THE FIXED ENGINE
# ---------------------------------------------------------------------------

def validate_trip_math(details: dict):
    """
    THE FIXED SINGLE validate_trip_math.
    - Uses _parse_date_string (pure Python, never fails on format).
    - Calculates trip duration correctly (inclusive).
    - Asks for clarification if dates are invalid or contradictory.
    - Returns updated details dict, or None on cancellation.
    """
    # Support both old key names and new ones
    arr_str = details.get("arrival_date") or details.get("arrival_time")
    ret_str = details.get("return_date")  or details.get("return_time")

    arr_date = _parse_date_string(arr_str)
    ret_date = _parse_date_string(ret_str)

    # If parsing failed, ask user to repeat
    if not arr_date or not ret_date:
        missing = []
        if not arr_date: missing.append("arrival")
        if not ret_date: missing.append("departure")
        Fast_DF_TTS.speak(
            f"I could not understand your {' and '.join(missing)} date. "
            "Please say the date clearly, for example: arriving 29th March 2026, "
            "departing 29th April 2026."
        )
        clarification = listen_for_input(timeout=30)
        if not clarification:
            Fast_DF_TTS.speak("No response. Trip planning cancelled.")
            return None
        re_data  = extract_initial_details(clarification)
        if not arr_date:
            arr_date = _parse_date_string(re_data.get("arrival_date"))
        if not ret_date:
            ret_date = _parse_date_string(re_data.get("return_date"))
        if not arr_date or not ret_date:
            Fast_DF_TTS.speak("Still unable to parse dates. Please restart and try again.")
            return None

    # Sanity check: departure must be after arrival
    if ret_date <= arr_date:
        Fast_DF_TTS.speak(
            f"Sir, your departure date of {ret_date.strftime('%B %d')} is on or before "
            f"your arrival date of {arr_date.strftime('%B %d')}. "
            "Please tell me the correct dates."
        )
        clarification = listen_for_input(timeout=30)
        if not clarification:
            return None
        re_data  = extract_initial_details(clarification)
        arr_date = _parse_date_string(re_data.get("arrival_date")) or arr_date
        ret_date = _parse_date_string(re_data.get("return_date"))  or ret_date

    # Inclusive calendar days: 29 Mar to 29 Apr = 32 days
    calculated_days = (ret_date - arr_date).days + 1

    # If user stated an explicit day count, verify
    user_days_raw = details.get("days")
    if user_days_raw and str(user_days_raw).lower() not in ("null", "none", ""):
        try:
            requested = int(
                str(user_days_raw).lower()
                .replace("days","").replace("day","").strip()
            )
            if abs(calculated_days - requested) > 1:
                Fast_DF_TTS.speak(
                    f"Sir, you mentioned {requested} days, but "
                    f"{arr_date.strftime('%B %d')} to {ret_date.strftime('%B %d')} "
                    f"is {calculated_days} days. Should I plan for {calculated_days} days "
                    f"based on your dates, or would you like to change something?"
                )
                clarification = listen_for_input(timeout=25)
                if clarification:
                    # If user says a specific number, use it; else trust calendar
                    nums = re.findall(r'\d+', clarification)
                    if nums:
                        try:
                            calculated_days = int(nums[0])
                        except ValueError:
                            pass
        except (ValueError, TypeError):
            pass

    # Write back clean, standardized values
    details["arrival_date"]  = arr_date.strftime("%B %d, %Y")
    details["return_date"]   = ret_date.strftime("%B %d, %Y")
    details["arrival_time"]  = details["arrival_date"]
    details["return_time"]   = details["return_date"]
    details["days"]          = calculated_days
    details["_arr_date_obj"] = arr_date
    details["_ret_date_obj"] = ret_date

    print(
        f"[Trip Planner] Dates validated: {arr_date} -> {ret_date} "
        f"| Total days: {calculated_days}"
    )
    return details


# ---------------------------------------------------------------------------
# Gather missing details
# ---------------------------------------------------------------------------

def gather_missing_details(details: dict):
    """
    Asks user for each field still null after initial extraction.
    Returns completed details dict, or None on cancellation.
    """
    destination = details.get("destination") or "your destination"

    questions = {
        "destination":  "Where would you like to go?",
        "travel_mode":  "Will you be traveling by flight, train, bus, or car?",
        "arrival_date": "What is your arrival date?",
        "return_date":  "What is your departure or return date?",
        "hotel_pref":   (
            "What kind of hotels do you prefer? "
            "For example: 5-star, budget, or boutique?"
        ),
        "food_pref":    (
            "What are your food preferences? "
            "For example: strictly vegetarian, local cuisine, or no restrictions?"
        ),
    }
    field_labels = {
        "destination":  "destination city or place",
        "travel_mode":  "travel mode — flight, train, bus, or car",
        "arrival_date": "arrival date",
        "return_date":  "departure or return date",
        "hotel_pref":   "hotel preference",
        "food_pref":    "food preference",
    }
    valid_modes = ["flight", "train", "car", "bus", "ship"]

    for key, question in questions.items():
        current  = details.get(key)
        is_empty = not current or str(current).lower() in ("null", "none", "")

        # Auto-detect international destination → force flight
        if key == "travel_mode" and is_empty:
            if check_international(destination):
                print(f"[Trip Planner] International: forcing flight mode.")
                details["travel_mode"] = "flight"
                continue

        # Reject garbled travel mode values
        if key == "travel_mode" and not is_empty:
            if not any(m in str(current).lower() for m in valid_modes):
                is_empty = True

        if not is_empty:
            continue

        Fast_DF_TTS.speak(question)
        answer = listen_for_input(timeout=20)

        if not answer or any(w in answer for w in ["cancel", "stop", "nevermind"]):
            Fast_DF_TTS.speak("Trip planning cancelled.")
            return None

        if key in ("arrival_date", "return_date"):
            # Store as-is; _parse_date_string handles messy strings later
            details[key] = answer
        else:
            details[key] = clean_trip_entity(field_labels[key], answer)

    return details


# ---------------------------------------------------------------------------
# Google Maps URL builder
# ---------------------------------------------------------------------------

def generate_google_maps_url(waypoints: list) -> str:
    """Generates an official Google Maps multi-stop directions URL."""
    waypoints = [w for w in waypoints if w.strip()]
    if len(waypoints) < 2:
        return ""
    origin      = urllib.parse.quote_plus(waypoints[0])
    destination = urllib.parse.quote_plus(waypoints[-1])
    url = (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={origin}&destination={destination}"
    )
    if len(waypoints) > 2:
        mids = [urllib.parse.quote_plus(w) for w in waypoints[1:-1]]
        url += "&waypoints=" + "%7C".join(mids)
    return url


# ---------------------------------------------------------------------------
# Chunked itinerary generation — solves the token limit problem
# ---------------------------------------------------------------------------

_CHUNK_SIZE = 7  # days per API call (safe token budget)


def _generate_hotel_block(destination: str, hotel_pref: str, food_pref: str) -> str:
    """Generates hotel recommendations as a separate focused API call."""
    prompt = (
        f"List exactly 3 {hotel_pref} hotels in {destination} "
        f"suitable for a traveler with {food_pref} food preference.\n\n"
        "For each hotel provide:\n"
        "- Hotel name\n"
        "- One sentence about why it suits these preferences\n"
        f"- Google link: [Search](https://www.google.com/search?q=HOTEL+NAME+"
        f"{urllib.parse.quote_plus(destination)})\n\n"
        "Output ONLY the 3 hotels. No intro, no outro."
    )
    return get_silent_nim_response(prompt)


def _generate_chunk(
    destination: str,
    hotel_pref: str,
    food_pref: str,
    chunk_days: list
) -> str:
    """
    Generates itinerary text for a list of (day_number, date) tuples.
    Verifies all days are present; retries missing ones once.
    """
    day_list_str = "\n".join(
        f"Day {n} ({d.strftime('%B %d, %Y')})"
        for n, d in chunk_days
    )
    dest_encoded = urllib.parse.quote_plus(destination)

    prompt = (
        f"You are a professional travel planner. "
        f"Generate itinerary for EXACTLY these days:\n{day_list_str}\n\n"
        f"Destination: {destination}\n"
        f"Hotel preference: {hotel_pref}\n"
        f"Food preference: {food_pref}\n\n"
        "STRICT RULES — follow every one:\n"
        f"1. Each day header MUST be exactly: 'Day N (Month DD, YYYY):'\n"
        "2. Write EXACTLY 4 bullet points per day.\n"
        f"3. Include 1 {food_pref} restaurant per day with link: "
        f"[Name](https://www.google.com/search?q=Name+{dest_encoded})\n"
        "4. End every day with one line: 'ROUTE: Location1, Location2, Location3'\n"
        "5. Group locations geographically (minimize travel distance).\n"
        f"6. Output ONLY the day plans. No intro, no outro, no hotel list.\n"
        f"7. You MUST include ALL {len(chunk_days)} days above. Do not stop early."
    )

    response = get_silent_nim_response(prompt)

    # Verify completeness
    missing = [
        (n, d) for n, d in chunk_days
        if not any(
            v in response
            for v in [f"Day {n} (", f"Day {n}:", f"day {n} ("]
        )
    ]

    if missing:
        print(f"[Trip Planner] Missing days {[n for n,_ in missing]}, retrying...")
        retry_list = "\n".join(
            f"Day {n} ({d.strftime('%B %d, %Y')})"
            for n, d in missing
        )
        retry_prompt = (
            f"Generate ONLY these missing days for {destination} "
            f"({hotel_pref} hotels, {food_pref} food):\n{retry_list}\n\n"
            "Same format: 'Day N (Month DD, YYYY):' + 4 bullets + 'ROUTE: ...' line."
        )
        retry = get_silent_nim_response(retry_prompt)
        response = response + "\n\n" + retry

    return response


def generate_full_itinerary(trip_data: dict) -> str:
    """
    Master generator. Splits trip into 7-day chunks, generates each,
    assembles them, processes ROUTE lines into Maps URLs.
    """
    destination = trip_data["destination"]
    hotel_pref  = trip_data["hotel_pref"]
    food_pref   = trip_data["food_pref"]
    total_days  = trip_data["days"]
    arr_date    = trip_data["_arr_date_obj"]

    # Build (day_number, date) list for all days
    all_days = [
        (i + 1, arr_date + datetime.timedelta(days=i))
        for i in range(total_days)
    ]

    # Split into 7-day chunks
    chunks = [all_days[i:i+_CHUNK_SIZE] for i in range(0, len(all_days), _CHUNK_SIZE)]
    print(f"[Trip Planner] {total_days} days | {len(chunks)} chunk(s) of max {_CHUNK_SIZE}")

    # Hotel block (single focused call)
    hotel_block = _generate_hotel_block(destination, hotel_pref, food_pref)

    # Generate each chunk
    raw_parts = []
    for idx, chunk in enumerate(chunks):
        start_day, end_day = chunk[0][0], chunk[-1][0]
        print(f"[Trip Planner] Chunk {idx+1}/{len(chunks)}: days {start_day}-{end_day}...")
        raw_parts.append(_generate_chunk(destination, hotel_pref, food_pref, chunk))

    raw_itinerary = "\n\n".join(raw_parts)

    # Process ROUTE: lines into clickable Maps URLs
    final_lines = []
    for line in raw_itinerary.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("ROUTE:"):
            locations = [
                loc.strip()
                for loc in stripped[6:].split(",")
                if loc.strip()
            ]
            url = generate_google_maps_url(locations)
            if url:
                final_lines.append(f"\n   Maps: {url}")
        else:
            final_lines.append(line)

    # Assemble final document with header
    header = (
        f"OPTIMUS TRIP PLAN — {destination.upper()}\n"
        f"{'=' * 60}\n"
        f"Arrival   : {trip_data['arrival_date']}\n"
        f"Departure : {trip_data['return_date']}\n"
        f"Duration  : {total_days} days\n"
        f"Hotels    : {hotel_pref}\n"
        f"Food      : {food_pref}\n"
        f"{'=' * 60}\n\n"
        f"RECOMMENDED HOTELS\n"
        f"{'-' * 40}\n"
        f"{hotel_block}\n\n"
        f"{'=' * 60}\n"
        f"DAY-BY-DAY ITINERARY\n"
        f"{'=' * 60}\n\n"
    )

    return header + "\n".join(final_lines)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def execute_trip_plan(command: str):
    """
    Full pipeline: Extract -> Gather missing -> Validate -> Generate -> Save -> Book
    """
    Fast_DF_TTS.speak("Initializing advanced trip planner. Let me gather your details.")

    # 1. Extract from initial command
    trip_data = extract_initial_details(command)

    # 2. Ask for any missing fields
    trip_data = gather_missing_details(trip_data)
    if not trip_data:
        return

    # 3. Parse and validate dates (pure Python — cannot fail)
    trip_data = validate_trip_math(trip_data)
    if not trip_data:
        return

    # 4. Confirm details back to user
    Fast_DF_TTS.speak(
        f"Details confirmed. Planning your {trip_data['days']}-day trip "
        f"to {trip_data['destination']}, "
        f"arriving {trip_data['arrival_date']}, "
        f"departing {trip_data['return_date']}. "
        f"Hotels: {trip_data['hotel_pref']}. Food: {trip_data['food_pref']}."
    )

    # 5. Generate full itinerary in chunks
    try:
        final_itinerary = generate_full_itinerary(trip_data)
    except Exception as e:
        print(f"[Trip Planner] Generation error: {e}")
        Fast_DF_TTS.speak(
            "I encountered an error generating the itinerary. Please try again."
        )
        return

    # 6. Save to Documents and open in Notepad
    safe_dest = str(trip_data["destination"]).replace(" ", "_")
    filename  = f"Trip_Plan_{safe_dest}_{datetime.datetime.now().strftime('%Y%m%d')}.txt"
    save_path = path.join(path.expanduser("~"), "Documents", filename)

    try:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(final_itinerary)
        subprocess.Popen(["notepad.exe", save_path])
        Fast_DF_TTS.speak(
            f"Your {trip_data['days']}-day trip plan is complete and saved "
            f"to your Documents folder."
        )
    except Exception as e:
        print(f"[Trip Planner] Save error: {e}")
        Fast_DF_TTS.speak(
            "The plan was generated but I could not save the file. "
            "Please check your Documents folder permissions."
        )

    time.sleep(1)

    # ─── Definitive email parser (inline, trip_planner copy) ────────
    def _parse_email_tp(raw):
        if not raw:
            return None
        import re as _r
        s = raw.lower().strip()
        _d = _r.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', s)
        if _d:
            return _d.group(0)
        s = _r.sub(r"(\w)'(\w)", r'\1\2', s)
        s = _r.sub(r'\bat\s+the\s+rate\b', '@', s)
        s = _r.sub(r'\bat\b', '@', s)
        s = _r.sub(r'\bdot\b', '.', s)
        if '@' in s:
            _at  = s.rfind('@')
            _loc = s[:_at]
            _dom = s[_at + 1:]
            _loc = _r.sub(r'(?<!\w)([a-z])( [a-z])+(?!\w)',
                          lambda m: m.group(0).replace(' ', ''), _loc)
            _loc = _r.sub(r'([a-z\d]+)\s+(\d+)', r'\1\2', _loc)
            _toks = _r.findall(r'[\w.+-]+', _loc)
            if not _toks:
                return None
            s = _toks[-1] + '@' + _r.sub(r'\s+', '', _dom)
        _m = _r.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', s)
        return _m.group(0) if _m else None

    import re as _re
    _EMAIL_AFF = {"yes","sure","please","yeah","yep","send","do","go",
                  "absolutely","ok","okay","email","mail","forward"}

    # 7. Offer to email the trip plan
    Fast_DF_TTS.speak(
        "Would you like me to email you this complete trip plan? "
        "Say yes and give me your email address."
    )
    email_resp = listen_for_input(timeout=25)
    if email_resp and set(_re.findall(r'\b\w+\b', email_resp.lower())) & _EMAIL_AFF:

        # Try extracting email from the first response directly
        email_addr = _parse_email_tp(email_resp)

        if not email_addr:
            Fast_DF_TTS.speak(
                "Please say your full email address. "
                "For example: prottus 2004 at the rate gmail dot com."
            )
            _raw2 = listen_for_input(timeout=35)
            email_addr = _parse_email_tp(_raw2) if _raw2 else None

            # If still only partial, ask once more for the domain
            if not email_addr and _raw2 and '@' not in _raw2.replace('at', ''):
                Fast_DF_TTS.speak(
                    "I got the username but not the provider. "
                    "Please say the complete address ending with at gmail dot com."
                )
                _raw3 = listen_for_input(timeout=35)
                email_addr = _parse_email_tp(_raw3) if _raw3 else None

        if email_addr:
            Fast_DF_TTS.speak(
                f"Perfect. Sending your {trip_data['days']}-day "
                f"{trip_data['destination']} itinerary to {email_addr} now."
            )
            try:
                from Automation.optimus_mailer import send_trip_plan_email
                sent = send_trip_plan_email(
                    recipient      = email_addr,
                    trip_data      = trip_data,
                    trip_plan_text = final_itinerary,
                )
                if sent:
                    Fast_DF_TTS.speak("Email sent successfully, Sir.")
                else:
                    Fast_DF_TTS.speak(
                        "Could not send the email. "
                        "Please configure optimus_mailer.py with your Gmail credentials."
                    )
            except Exception as _e:
                print(f"[Trip Planner] Email error: {_e}")
                Fast_DF_TTS.speak(
                    "Email sending failed. Please check optimus_mailer.py."
                )
        else:
            Fast_DF_TTS.speak(
                "I could not understand the email address. Skipping email."
            )

        # 8. Offer transport booking
    Fast_DF_TTS.speak(
        f"Would you also like me to search for {trip_data['travel_mode']} tickets "
        f"to {trip_data['destination']}?"
    )
    response = listen_for_input(timeout=20)

    _TRANSPORT_YES = {"yes","sure","please","yeah","yep","book","open",
                      "go","ahead","absolutely","ok","okay","search","find","proceed"}
    _is_transport_yes = (
        response is not None
        and bool(set(re.findall(r'\b\w+\b', response.lower())) & _TRANSPORT_YES)
    )
    if _is_transport_yes:
        try:
            execute_transport_booking(prefill_data={
                "origin":       None,
                "destination":  trip_data["destination"],
                "travel_mode":  trip_data["travel_mode"],
                "date":         trip_data["arrival_date"],
                "arrival_date": trip_data["arrival_date"],
                "passengers":   None,
                "trip_type":    "round-trip",
                "return_date":  trip_data["return_date"],
                "days":         trip_data["days"],
            })
        except Exception as _te:
            import traceback
            print(f"[Trip Planner] Transport error:\n{traceback.format_exc()}")
            Fast_DF_TTS.speak(
                "I encountered an issue with transport booking. "
                "You can say Optimus book flight anytime to try again."
            )
    else:
        Fast_DF_TTS.speak(
            f"Wonderful. Enjoy your {trip_data['days']}-day adventure "
            f"in {trip_data['destination']}, Sir. Safe travels."
        )