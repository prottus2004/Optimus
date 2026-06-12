import os
import re
import json
import time
import datetime
import webbrowser
import urllib.parse
import pygame
from os import getcwd

from TextToSpeech import Fast_DF_TTS
from Automation.nim_integration import get_silent_nim_response


# ─────────────────────────────────────────────────────────────
# Echo filter
# ─────────────────────────────────────────────────────────────
_BOOKING_ECHOES = [
    "where will you be departing from",
    "which city or airport will you be departing",
    "what is your destination",
    "will you be traveling by flight",
    "is this a one-way ticket",
    "what date will you be departing",
    "what is your departure date",
    "what date will you be returning",
    "and what is your return date",
    "how many passengers",
    "which class would you prefer",
    "do you have a seat preference",
    "what is your email",
    "please confirm",
    "initializing transport booking",
    "shall i open",
    "for example",
    "economy, business, or first",
    "window, aisle, or no preference",
    "one-way or round trip",
    "is this a one-way journey or a round trip",
    "flight, train, bus",
    "since this is a domestic route",
    "since this is an international route",
    "opening booking platforms",
    "all booking platforms",
    "here is a summary",
    "no problem. please tell me",
]

# Affirmative words that constitute a genuine "yes"
_AFFIRMATIVES = {"yes", "sure", "please", "yeah", "yep", "go ahead",
                 "book", "open", "do it", "absolutely", "okay", "ok",
                 "proceed", "correct", "right", "affirmative"}

# Negative/cancel words
_NEGATIVES = {"no", "cancel", "stop", "nevermind", "never mind",
              "don't", "dont", "skip", "exit", "quit", "wrong",
              "incorrect", "change", "different"}


def _is_booking_echo(text: str) -> bool:
    t = text.lower().strip()
    for fragment in _BOOKING_ECHOES:
        if fragment in t:
            return True
    if len(t.replace(" ", "")) < 2:
        return True
    return False


def _is_clear_affirmative(text: str) -> bool:
    """Returns True only if the response contains a genuine affirmative word."""
    if not text:
        return False
    t = text.lower().strip()
    words = set(re.findall(r'\b\w+\b', t))
    return bool(words & _AFFIRMATIVES)


def _is_clear_negative(text: str) -> bool:
    if not text:
        return False
    t = text.lower().strip()
    words = set(re.findall(r'\b\w+\b', t))
    return bool(words & _NEGATIVES)


# ─────────────────────────────────────────────────────────────
# Core listen_for_input — echo-immune, noise-gated, lock-aware
# ─────────────────────────────────────────────────────────────
def listen_for_input(timeout: int = 20, min_words: int = 1) -> str:
    """
    Polls input.txt for new voice input.
    min_words: minimum number of real words required (noise gate).
               Set to 1 for simple yes/no, 2+ for factual answers.
    Returns the cleaned string or None on timeout.
    """
    input_file = f"{getcwd()}\\input.txt"
    lock_file  = f"{getcwd()}\\prompt.lock"

    # Wait for TTS to finish
    try:
        if pygame.mixer.get_init():
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
    except Exception:
        pass

    # Echo decay window
    time.sleep(2.0)

    # Clear any echo that landed during TTS
    try:
        with open(input_file, "w", encoding="utf-8") as f:
            pass
    except Exception:
        pass

    last_read  = ""
    start_time = time.time()

    try:
        with open(lock_file, "w") as f:
            pass

        while True:
            if time.time() - start_time > timeout:
                return None
            try:
                with open(input_file, "r", encoding="utf-8") as f:
                    current = f.read().lower().strip()

                if current and current != last_read:
                    last_read = current
                    # Clear immediately
                    with open(input_file, "w", encoding="utf-8") as f:
                        pass

                    # Noise gate: reject if too few real words
                    real_words = re.findall(r'\b[a-z]{2,}\b', current)
                    if len(real_words) < min_words:
                        print(f"[Transport] Noise rejected (too short): '{current}'")
                        continue

                    if _is_booking_echo(current):
                        print(f"[Transport] Echo rejected: '{current[:60]}'")
                        time.sleep(0.8)
                        continue

                    print(f"[Transport] User: '{current}'")
                    return current

            except Exception:
                pass
            time.sleep(0.4)

    finally:
        if os.path.exists(lock_file):
            try:
                os.remove(lock_file)
            except Exception:
                pass


# ─────────────────────────────────────────────────────────────
# JSON helpers
# ─────────────────────────────────────────────────────────────
def _extract_json(text: str) -> dict:
    try:
        s = text.find('{')
        e = text.rfind('}') + 1
        if s != -1 and e > s:
            return json.loads(text[s:e])
    except Exception:
        pass
    return {}


def _clean_entity(field_type: str, raw: str) -> str:
    """Uses LLM to strip filler and return the core value."""
    prompt = (
        f'Extract the core "{field_type}" from: "{raw}".\n'
        'Rules:\n'
        '1. Convert spoken numbers to digits (e.g. "two" → "2").\n'
        '2. Keep city/airport names clean and properly capitalised.\n'
        '3. Keep dates as plain English (e.g. "March 29 2026").\n'
        '4. Output ONLY valid JSON: {"value": "extracted"}'
    )
    resp   = get_silent_nim_response(prompt)
    parsed = _extract_json(resp)
    if parsed.get("value"):
        return str(parsed["value"]).strip()
    m = re.search(r'"value"\s*:\s*"([^"]+)"', resp)
    return m.group(1).strip() if m else raw.strip()


# ─────────────────────────────────────────────────────────────
# Null check — robust
# ─────────────────────────────────────────────────────────────
def _is_null(val) -> bool:
    """Returns True if a value is genuinely missing/empty."""
    if val is None:
        return True
    s = str(val).lower().strip()
    return s in ("", "null", "none", "n/a", "not specified", "unknown", "0")


# ─────────────────────────────────────────────────────────────
# Pure-Python date parser
# ─────────────────────────────────────────────────────────────
_MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
}


def _parse_date(s: str) -> datetime.date:
    if not s:
        return None
    s = str(s).lower().strip()
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        pass
    s = re.sub(r'(\d+)(st|nd|rd|th)\b', r'\1', s)
    s = s.replace(" of ", " ").replace(",", " ")
    s = re.sub(r'\s+', ' ', s).strip()
    for fmt in ("%B %d %Y", "%d %B %Y", "%b %d %Y", "%d %b %Y",
                "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    tokens = s.split()
    day = month = year = None
    for t in tokens:
        if t.isdigit():
            v = int(t)
            if 1000 <= v <= 9999:
                year = v
            elif 1 <= v <= 31 and day is None:
                day = v
        elif t in _MONTH_MAP:
            month = _MONTH_MAP[t]
    if day and month and year:
        try:
            return datetime.date(year, month, day)
        except ValueError:
            pass
    return None


def _fmt_date(d: datetime.date) -> str:
    return d.strftime("%B %d, %Y") if d else "Not specified"


# ─────────────────────────────────────────────────────────────
# Email parser — handles "at the rate", "at", "@"
# ─────────────────────────────────────────────────────────────
def _parse_email_from_speech(speech: str) -> str:
    """
    Definitive spoken-email parser — handles all STT variants:
      "yes please email it to p r o t t u s 2004 at the rate gmail.com"
      "it's p r o t t u s 2004 at the rate gmail.com"
      "my email is prottus 2004 at gmail dot com"
      "prottus2004@gmail.com"
    """
    if not speech:
        return None
    s = speech.lower().strip()

    # 1. Passthrough — typed email already present
    _d = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', s)
    if _d:
        return _d.group(0)

    # 2. Strip contractions: "it's" -> "its", "that's" -> "thats"
    s = re.sub(r"(\w)'(\w)", r'\1\2', s)

    # 3. Spoken separators — "at the rate" MUST come before "at"
    s = re.sub(r'\bat\s+the\s+rate\b', '@', s)
    s = re.sub(r'\bat\b', '@', s)
    s = re.sub(r'\bdot\b', '.', s)

    # 4. Collapse letter/digit sequences in local part
    if '@' in s:
        _at  = s.rfind('@')
        _loc = s[:_at]
        _dom = s[_at + 1:]
        # "p r o t t u s" -> "prottus"
        _loc = re.sub(r'(?<!\w)([a-z])( [a-z])+(?!\w)',
                      lambda m: m.group(0).replace(' ', ''), _loc)
        # "prottus 2004" -> "prottus2004"
        _loc = re.sub(r'([a-z\d]+)\s+(\d+)', r'\1\2', _loc)
        # Extract LAST valid token — strips ALL preamble automatically
        _toks = re.findall(r'[\w.+-]+', _loc)
        if not _toks:
            return None
        _loc  = _toks[-1]
        _dom  = re.sub(r'\s+', '', _dom)
        s     = _loc + '@' + _dom

    # 5. Final search for valid email
    _m = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', s)
    return _m.group(0) if _m else None

# ─────────────────────────────────────────────────────────────
# Geography constants
# ─────────────────────────────────────────────────────────────
_DOMESTIC_INDIA = {
    "delhi", "mumbai", "bangalore", "bengaluru", "chennai", "hyderabad",
    "kolkata", "pune", "ahmedabad", "jaipur", "lucknow", "kochi", "cochin",
    "goa", "surat", "nagpur", "indore", "bhopal", "patna", "chandigarh",
    "bhubaneswar", "varanasi", "agra", "coimbatore", "visakhapatnam", "vizag",
    "shimla", "manali", "darjeeling", "gangtok", "shillong", "guwahati",
    "amritsar", "jodhpur", "udaipur", "mysore", "mysuru", "mangalore",
    "tiruchirappalli", "trichy", "madurai", "pondicherry", "ranchi", "raipur",
}

_IATA_MAP = {
    "kolkata": "CCU", "calcutta": "CCU", "netaji subhas chandra bose": "CCU",
    "mumbai": "BOM", "bombay": "BOM",
    "delhi": "DEL", "new delhi": "DEL",
    "bangalore": "BLR", "bengaluru": "BLR",
    "chennai": "MAA", "madras": "MAA",
    "hyderabad": "HYD", "pune": "PNQ",
    "ahmedabad": "AMD", "goa": "GOI",
    "kochi": "COK", "cochin": "COK",
    "jaipur": "JAI", "lucknow": "LKO",
    "guwahati": "GAU", "patna": "PAT",
    "bhubaneswar": "BBI", "varanasi": "VNS",
    "amritsar": "ATQ", "chandigarh": "IXC",
    "dubai": "DXB", "london": "LHR",
    "new york": "JFK", "paris": "CDG",
    "singapore": "SIN", "bangkok": "BKK",
    "tokyo": "NRT", "bali": "DPS", "denpasar": "DPS",
    "kuala lumpur": "KUL", "hong kong": "HKG",
    "sydney": "SYD", "toronto": "YYZ",
    "los angeles": "LAX", "san francisco": "SFO",
    "chicago": "ORD", "abu dhabi": "AUH",
    "doha": "DOH", "riyadh": "RUH",
    "istanbul": "IST", "rome": "FCO",
    "amsterdam": "AMS", "frankfurt": "FRA",
    "zurich": "ZRH", "madrid": "MAD",
    "barcelona": "BCN", "milan": "MXP",
    "beijing": "PEK", "shanghai": "PVG",
    "seoul": "ICN", "osaka": "KIX",
    "cairo": "CAI", "nairobi": "NBO",
    "johannesburg": "JNB", "cape town": "CPT",
    "maldives": "MLE", "colombo": "CMB",
    "kathmandu": "KTM", "dhaka": "DAC",
    "karachi": "KHI", "lahore": "LHE",
}


# City name slugs for Ixigo (/flights/from-to format) and Yatra (from-city param)
# Format: IATA -> (ixigo_slug, yatra_city_name)
_CITY_NAME_MAP = {
    "CCU": ("kolkata", "Kolkata"),
    "BOM": ("mumbai", "Mumbai"),
    "DEL": ("delhi", "New Delhi"),
    "BLR": ("bengaluru", "Bengaluru"),
    "MAA": ("chennai", "Chennai"),
    "HYD": ("hyderabad", "Hyderabad"),
    "PNQ": ("pune", "Pune"),
    "AMD": ("ahmedabad", "Ahmedabad"),
    "GOI": ("goa", "Goa"),
    "COK": ("kochi", "Kochi"),
    "JAI": ("jaipur", "Jaipur"),
    "LKO": ("lucknow", "Lucknow"),
    "GAU": ("guwahati", "Guwahati"),
    "PAT": ("patna", "Patna"),
    "BBI": ("bhubaneswar", "Bhubaneswar"),
    "VNS": ("varanasi", "Varanasi"),
    "ATQ": ("amritsar", "Amritsar"),
    "IXC": ("chandigarh", "Chandigarh"),
    "DXB": ("dubai", "Dubai"),
    "LHR": ("london", "London"),
    "JFK": ("new-york", "New York"),
    "CDG": ("paris", "Paris"),
    "SIN": ("singapore", "Singapore"),
    "BKK": ("bangkok", "Bangkok"),
    "NRT": ("tokyo", "Tokyo"),
    "DPS": ("bali", "Bali"),
    "KUL": ("kuala-lumpur", "Kuala Lumpur"),
    "HKG": ("hong-kong", "Hong Kong"),
    "SYD": ("sydney", "Sydney"),
    "YYZ": ("toronto", "Toronto"),
    "LAX": ("los-angeles", "Los Angeles"),
    "SFO": ("san-francisco", "San Francisco"),
    "ORD": ("chicago", "Chicago"),
    "AUH": ("abu-dhabi", "Abu Dhabi"),
    "DOH": ("doha", "Doha"),
    "IST": ("istanbul", "Istanbul"),
    "FCO": ("rome", "Rome"),
    "AMS": ("amsterdam", "Amsterdam"),
    "FRA": ("frankfurt", "Frankfurt"),
    "MAD": ("madrid", "Madrid"),
    "BCN": ("barcelona", "Barcelona"),
    "PEK": ("beijing", "Beijing"),
    "ICN": ("seoul", "Seoul"),
    "CAI": ("cairo", "Cairo"),
    "JNB": ("johannesburg", "Johannesburg"),
    "MLE": ("maldives", "Maldives"),
    "CMB": ("colombo", "Colombo"),
    "KTM": ("kathmandu", "Kathmandu"),
}


def _get_iata(city: str) -> str:
    """
    Converts any city name or airport description to an IATA code.
    Handles full airport names like "Netaji Subhas Chandra Bose International Airport Kolkata"
    by scanning the full string for any known city name.
    """
    if not city:
        return "XXX"
    c = city.lower().strip()

    # Direct lookup first
    if c in _IATA_MAP:
        return _IATA_MAP[c]

    # Scan for any known city name within the full string
    # Sort by length descending so "new delhi" matches before "delhi"
    for key in sorted(_IATA_MAP.keys(), key=len, reverse=True):
        if key in c:
            return _IATA_MAP[key]

    # Last resort: first 3 chars uppercase
    return city.strip().upper()[:3]


def _is_international(origin: str, dest: str) -> bool:
    """
    True if origin and destination are in different countries.
    SAFE: validates inputs before calling LLM.
    Falls back to domestic if LLM fails.
    """
    # Safety guard — never pass None to LLM
    if not origin or not dest:
        return False
    if origin.lower().strip() == dest.lower().strip():
        return False

    # Fast check: if both in known Indian cities, it's domestic
    origin_lower = origin.lower().strip()
    dest_lower   = dest.lower().strip()
    if origin_lower in _DOMESTIC_INDIA and dest_lower in _DOMESTIC_INDIA:
        return False

    # If dest is clearly not in India (known international)
    intl_known = {
        "dubai", "london", "new york", "paris", "singapore", "bangkok",
        "tokyo", "bali", "kuala lumpur", "hong kong", "sydney", "toronto",
        "los angeles", "san francisco", "chicago", "abu dhabi", "doha",
        "istanbul", "rome", "amsterdam", "frankfurt", "zurich", "madrid",
        "barcelona", "milan", "beijing", "shanghai", "seoul", "osaka",
        "cairo", "nairobi", "johannesburg", "cape town", "new zealand",
        "maldives", "mauritius", "sri lanka", "nepal", "bhutan", "myanmar",
        "vietnam", "cambodia", "philippines", "indonesia",
    }
    if dest_lower in intl_known:
        return True

    # LLM fallback for edge cases
    try:
        prompt = (
            f"Are '{origin}' and '{dest}' in the SAME country? "
            "Reply ONLY with 'YES' or 'NO'."
        )
        result = get_silent_nim_response(prompt)
        return "NO" in result.strip().upper()
    except Exception as e:
        print(f"[Transport] Geography check failed: {e}. Assuming domestic.")
        return False


# ─────────────────────────────────────────────────────────────
# Initial extraction from voice command
# ─────────────────────────────────────────────────────────────
def _extract_booking_details(command: str) -> dict:
    if not command or not command.strip():
        return {
            "origin": None, "destination": None, "travel_mode": None,
            "trip_type": None, "depart_date": None, "return_date": None,
            "passengers": None, "seat_class": None, "seat_pref": None,
        }

    prompt = (
        f'Extract ALL transport booking details from: "{command}"\n\n'
        'Return ONLY raw JSON with EXACTLY these keys:\n'
        '"origin"        — departure city/airport (string or null)\n'
        '"destination"   — arrival city/airport (string or null)\n'
        '"travel_mode"   — flight/train/bus/cab (string or null)\n'
        '"trip_type"     — ONLY set if user EXPLICITLY says one-way or round trip (string or null)\n'
        '"depart_date"   — departure date in plain English (string or null)\n'
        '"return_date"   — return date if round-trip (string or null)\n'
        '"passengers"    — number as digit string (string or null)\n'
        '"seat_class"    — economy/business/first/sleeper/ac (string or null)\n'
        '"seat_pref"     — window/aisle/no preference (string or null)\n\n'
        'RULES: trip_type must be null unless user explicitly stated it. Missing = null. ONLY raw JSON. No markdown.'
    )
    data = _extract_json(get_silent_nim_response(prompt))
    template = {
        "origin": None, "destination": None, "travel_mode": None,
        "trip_type": None, "depart_date": None, "return_date": None,
        "passengers": None, "seat_class": None, "seat_pref": None,
    }
    if data:
        template.update({k: v for k, v in data.items() if k in template})
    return template


# ─────────────────────────────────────────────────────────────
# Missing details gathering — intelligent & conversational
# ─────────────────────────────────────────────────────────────
def gather_missing_details(d: dict) -> dict:
    """
    Asks ONLY for fields that are still null.
    Prefilled fields from trip_planner are respected without re-asking.
    Geography intelligence auto-sets travel_mode for international routes.
    """

    # ── 1. Origin ──────────────────────────────────────────────
    if _is_null(d.get("origin")):
        Fast_DF_TTS.speak("Which city or airport will you be departing from?")
        ans = listen_for_input(timeout=25, min_words=1)
        if not ans:
            return None
        d["origin"] = _clean_entity("departure city or airport", ans)

    # ── 2. Destination ─────────────────────────────────────────
    if _is_null(d.get("destination")):
        Fast_DF_TTS.speak("What is your destination city or airport?")
        ans = listen_for_input(timeout=25, min_words=1)
        if not ans:
            return None
        d["destination"] = _clean_entity("destination city or airport", ans)

    # ── 3. Geography check — ONLY after both origin AND dest confirmed ──
    origin = d.get("origin", "")
    dest   = d.get("destination", "")

    if not _is_null(origin) and not _is_null(dest):
        intl = _is_international(origin, dest)
        d["_is_international"] = intl
        print(f"[Transport] {'International' if intl else 'Domestic'} route: {origin} → {dest}")

        # Auto-set mode for international
        if intl and _is_null(d.get("travel_mode")):
            d["travel_mode"] = "flight"
            print(f"[Transport] International route — mode auto-set to flight.")
    else:
        d["_is_international"] = False
        intl = False

    # ── 4. Travel mode (only ask if domestic and not set) ──────
    if _is_null(d.get("travel_mode")):
        Fast_DF_TTS.speak(
            f"Will you be traveling by flight, train, or bus?"
        )
        ans = listen_for_input(timeout=20, min_words=1)
        if not ans:
            return None
        d["travel_mode"] = _clean_entity("travel mode — flight, train, bus, or cab", ans)

    # ── 5. Trip type — ALWAYS ask for flights; never assume ──────
    mode_check = str(d.get("travel_mode", "")).lower()
    if _is_null(d.get("trip_type")) or (
        "flight" in mode_check and str(d.get("trip_type","")).lower() == "one-way"
        and not d.get("_trip_type_confirmed")
    ):
        Fast_DF_TTS.speak("Is this a one-way journey or a round trip?")
        ans = listen_for_input(timeout=20, min_words=1)
        if not ans:
            return None
        raw = ans.lower()
        if any(w in raw for w in ["round", "return", "both", "back"]):
            d["trip_type"] = "round-trip"
        else:
            d["trip_type"] = "one-way"
        d["_trip_type_confirmed"] = True

    # ── 6. Departure date ──────────────────────────────────────
    if _is_null(d.get("depart_date")):
        Fast_DF_TTS.speak("What is your departure date?")
        ans = listen_for_input(timeout=25, min_words=2)
        if not ans:
            return None
        d["depart_date"] = _clean_entity("departure date", ans)

    # ── 7. Return date (only for round-trip) ───────────────────
    if "round" in str(d.get("trip_type", "")).lower():
        if _is_null(d.get("return_date")):
            Fast_DF_TTS.speak("And what is your return date?")
            ans = listen_for_input(timeout=25, min_words=2)
            if not ans:
                return None
            d["return_date"] = _clean_entity("return date", ans)

    # ── 8. Passengers ──────────────────────────────────────────
    if _is_null(d.get("passengers")):
        Fast_DF_TTS.speak("How many passengers will be traveling?")
        ans = listen_for_input(timeout=15, min_words=1)
        if not ans:
            return None
        d["passengers"] = _clean_entity("number of passengers as a digit", ans)

    # ── 9. Seat class — flight or long train only ───────────────
    mode = str(d.get("travel_mode", "")).lower()
    if mode in ("flight", "train") and _is_null(d.get("seat_class")):
        if mode == "flight":
            Fast_DF_TTS.speak(
                "Which class would you prefer? Economy, Business, or First Class?"
            )
        else:
            Fast_DF_TTS.speak(
                "Which class would you prefer? Sleeper, AC 3-tier, AC 2-tier, or First AC?"
            )
        ans = listen_for_input(timeout=20, min_words=1)
        if not ans:
            return None
        d["seat_class"] = _clean_entity("seat class", ans)

    # ── 10. Seat preference (flight only) ──────────────────────
    if mode == "flight" and _is_null(d.get("seat_pref")):
        Fast_DF_TTS.speak(
            "Do you have a seat preference? Window, aisle, or no preference?"
        )
        ans = listen_for_input(timeout=20, min_words=1)
        if not ans:
            return None
        raw = (ans or "").lower()
        if "window" in raw:
            d["seat_pref"] = "window"
        elif "aisle" in raw:
            d["seat_pref"] = "aisle"
        else:
            d["seat_pref"] = "no preference"

    return d


# ─────────────────────────────────────────────────────────────
# Shared: open portals + optional email
# ─────────────────────────────────────────────────────────────
def _open_portals_and_email(urls: dict, d: dict):
    """Opens every URL in order, then offers email summary."""
    mode      = str(d.get("travel_mode", "transport")).lower()
    # Safe title — never crashes on None
    mode_name = mode.strip().capitalize() if mode.strip() else "Transport"

    Fast_DF_TTS.speak(
        f"Opening {len(urls)} booking platform{'s' if len(urls) > 1 else ''} "
        f"for your {mode_name} "
        f"from {d.get('origin', 'your origin')} "
        f"to {d.get('destination', 'your destination')}. "
        "Compare and choose the best one."
    )
    for name, url in urls.items():
        try:
            webbrowser.open(url)
            print(f"[Transport] Opened: {name} → {url}")
            time.sleep(0.9)
        except Exception as e:
            print(f"[Transport] Could not open {name}: {e}")

    Fast_DF_TTS.speak(
        "All platforms are now open. "
        "Would you like me to email you a summary of this booking?"
    )
    email_response = listen_for_input(timeout=20, min_words=1)
    if email_response and _is_clear_affirmative(email_response):
        Fast_DF_TTS.speak("Please say your email address clearly.")
        email_input = listen_for_input(timeout=30, min_words=2)
        if email_input:
            email_addr = _parse_email_from_speech(email_input)
            if email_addr:
                Fast_DF_TTS.speak(f"Got it. Sending the summary to {email_addr}.")
                try:
                    from Automation.optimus_mailer import send_booking_email
                    send_booking_email(
                        recipient=email_addr,
                        booking=d,
                        urls=urls,
                        trip_plan=None
                    )
                except Exception as e:
                    print(f"[Transport] Email error: {e}")
                    Fast_DF_TTS.speak(
                        "I was unable to send the email. "
                        "Please check your Gmail credentials in optimus_mailer.py."
                    )
            else:
                Fast_DF_TTS.speak("I could not parse that email address. Skipping.")
        else:
            Fast_DF_TTS.speak("No email received. Skipping.")
    else:
        Fast_DF_TTS.speak(
            f"All done, Sir. Your {mode_name} search is open. Have a great journey."
        )


def _confirm_and_proceed(d: dict, summary: str) -> bool:
    """Reads out summary, gets confirmation, handles corrections. Returns True to proceed."""
    Fast_DF_TTS.speak(summary)
    confirmation = listen_for_input(timeout=20, min_words=1)
    if not confirmation:
        Fast_DF_TTS.speak("No response received. Booking cancelled.")
        return False
    if _is_clear_negative(confirmation):
        Fast_DF_TTS.speak("No problem. Please tell me what needs to be changed.")
        correction = listen_for_input(timeout=25, min_words=2)
        if correction:
            corrected = _extract_booking_details(correction)
            for k, v in corrected.items():
                if not _is_null(v):
                    d[k] = v
        else:
            Fast_DF_TTS.speak("Booking cancelled.")
            return False
        # Re-confirm after correction
        Fast_DF_TTS.speak(_build_confirmation_text(d))
        final = listen_for_input(timeout=20, min_words=1)
        if not final or not _is_clear_affirmative(final):
            Fast_DF_TTS.speak("Booking cancelled.")
            return False
        return True
    elif not _is_clear_affirmative(confirmation):
        Fast_DF_TTS.speak("Should I open the booking portals? Please say yes or no.")
        retry = listen_for_input(timeout=15, min_words=1)
        if not retry or not _is_clear_affirmative(retry):
            Fast_DF_TTS.speak("Booking cancelled.")
            return False
    return True


# ─────────────────────────────────────────────────────────────
# URL builders — one per mode
# ─────────────────────────────────────────────────────────────
def _build_urls(d: dict) -> dict:
    """
    Master URL dispatcher — delegates to per-mode builder.
    Kept for backward compatibility with trip_planner.py.
    """
    mode = str(d.get("travel_mode", "flight")).lower()
    if mode == "flight":
        return _urls_flight(d)
    elif mode == "train":
        return _urls_train(d)
    elif mode == "bus":
        return _urls_bus(d)
    elif mode in ("cab", "taxi", "car"):
        return _urls_cab(d)
    return {}


def _urls_flight(d: dict) -> dict:
    """
    Flight URL builder.
    Platforms: MakeMyTrip · Google Flights · Skyscanner
    All three confirmed working as of March 2026.
    """
    origin    = d.get("origin", "") or ""
    dest      = d.get("destination", "") or ""
    dep_raw   = d.get("depart_date", "") or ""
    ret_raw   = d.get("return_date", "") or ""
    trip      = str(d.get("trip_type", "one-way")).lower()
    cls       = str(d.get("seat_class", "economy")).lower()
    intl      = d.get("_is_international", False)
    try:
        pax = max(1, min(int(str(d.get("passengers", "1") or "1")), 9))
    except (ValueError, TypeError):
        pax = 1

    dep_date  = _parse_date(dep_raw)
    ret_date  = _parse_date(ret_raw)
    is_round  = "round" in trip
    orig_iata = _get_iata(origin)
    dest_iata = _get_iata(dest)

    if "business" in cls:
        cls_mmt, cls_sky = "B", "business"
    elif "first" in cls:
        cls_mmt, cls_sky = "F", "first"
    else:
        cls_mmt, cls_sky = "E", "economy"

    urls = {}

    # No date — fall back to Google search
    if not dep_date:
        q = f"book flight from {origin} to {dest}"
        urls["Google Flights"] = (
            f"https://www.google.com/travel/flights?"
            f"q={urllib.parse.quote_plus(q)}"
        )
        return urls

    dep_mmt  = dep_date.strftime("%d/%m/%Y")
    ret_mmt  = ret_date.strftime("%d/%m/%Y") if ret_date else ""
    dep_sky  = dep_date.strftime("%y%m%d")
    ret_sky  = ret_date.strftime("%y%m%d") if ret_date else ""
    dep_gf   = dep_date.strftime("%B %d %Y")

    # 1. MakeMyTrip — confirmed working
    mmt_intl = "true" if intl else "false"
    if is_round and ret_mmt:
        mmt_itin = f"{orig_iata}-{dest_iata}-{dep_mmt}_{dest_iata}-{orig_iata}-{ret_mmt}"
        mmt_trip = "R"
    else:
        mmt_itin = f"{orig_iata}-{dest_iata}-{dep_mmt}"
        mmt_trip = "O"
    urls["MakeMyTrip"] = (
        f"https://www.makemytrip.com/flight/search?"
        f"itinerary={mmt_itin}"
        f"&tripType={mmt_trip}&paxType=A-{pax}_C-0_I-0"
        f"&intl={mmt_intl}&cabinClass={cls_mmt}"
    )

    # 2. Google Flights — confirmed working
    gf_q = f"flights from {origin} to {dest} {dep_gf}"
    if is_round and ret_date:
        gf_q += f" return {ret_date.strftime('%B %d %Y')}"
    urls["Google Flights"] = (
        f"https://www.google.com/travel/flights?"
        f"q={urllib.parse.quote_plus(gf_q)}"
    )

    # 3. Skyscanner — confirmed working
    sky = (
        f"https://www.skyscanner.co.in/transport/flights/"
        f"{orig_iata.lower()}/{dest_iata.lower()}/{dep_sky}/"
    )
    if is_round and ret_sky:
        sky += f"{ret_sky}/"
    sky += f"?adultsv2={pax}&cabinclass={cls_sky}&rtn={'1' if is_round else '0'}"
    urls["Skyscanner"] = sky

    return urls


def _urls_train(d: dict) -> dict:
    """
    Train URL builder.
    Platforms: IRCTC · MakeMyTrip Trains
    IRCTC: journeyDate must be DD-MM-YYYY (not YYYYMMDD).
    MMT:   uses city-name slugs from _CITY_NAME_MAP.
    """
    origin    = d.get("origin", "") or ""
    dest      = d.get("destination", "") or ""
    dep_raw   = d.get("depart_date", "") or ""
    cls       = str(d.get("seat_class", "sleeper")).lower()
    dep_date  = _parse_date(dep_raw)
    orig_iata = _get_iata(origin)
    dest_iata = _get_iata(dest)

    # IRCTC class code mapping — comprehensive
    cls_irctc = "3A"  # default: AC 3-tier
    if "sleeper" in cls or "sl" in cls:
        cls_irctc = "SL"
    elif "ac 2" in cls or "2a" in cls or "2 tier" in cls:
        cls_irctc = "2A"
    elif "ac 3" in cls or "3a" in cls or "3 tier" in cls:
        cls_irctc = "3A"
    elif "first ac" in cls or "1a" in cls or "1st ac" in cls:
        cls_irctc = "1A"
    elif "chair" in cls or "cc" in cls:
        cls_irctc = "CC"

    urls = {}

    # No date — IRCTC search page (user fills date manually)
    if not dep_date:
        urls["IRCTC"] = (
            f"https://www.irctc.co.in/nget/train-search?"
            f"fromStation={orig_iata}&toStation={dest_iata}"
            f"&classType={cls_irctc}&quota=GN"
        )
        urls["MakeMyTrip Trains"] = "https://www.makemytrip.com/railways/"
        return urls

    # IRCTC: journeyDate = DD-MM-YYYY (their new frontend requirement)
    dep_irctc = dep_date.strftime("%d-%m-%Y")
    dep_ymd   = dep_date.strftime("%Y%m%d")

    urls["IRCTC"] = (
        f"https://www.irctc.co.in/nget/train-search?"
        f"fromStation={orig_iata}"
        f"&toStation={dest_iata}"
        f"&journeyDate={dep_irctc}"
        f"&classType={cls_irctc}&quota=GN"
    )

    # MakeMyTrip Trains: city slugs from map, fallback to cleaned city name
    orig_slug = _CITY_NAME_MAP.get(orig_iata, (origin.lower().replace(' ', '-'), origin))[0]
    dest_slug = _CITY_NAME_MAP.get(dest_iata, (dest.lower().replace(' ', '-'), dest))[0]
    urls["MakeMyTrip Trains"] = (
        f"https://www.makemytrip.com/railways/"
        f"{orig_slug}-to-{dest_slug}/?departDate={dep_ymd}"
    )

    return urls


def _urls_bus(d: dict) -> dict:
    """
    Bus URL builder.
    Platform: RedBus only (Ixigo Bus returns 404 as of 2026).
    RedBus confirmed format: /bus-tickets/{origin}-to-{dest}?onward=DD-Mon-YYYY
    """
    origin   = d.get("origin", "") or ""
    dest     = d.get("destination", "") or ""
    dep_raw  = d.get("depart_date", "") or ""
    dep_date = _parse_date(dep_raw)

    orig_slug = origin.lower().replace(' ', '-')
    dest_slug = dest.lower().replace(' ', '-')

    urls = {}
    if not dep_date:
        urls["RedBus"] = (
            f"https://www.redbus.in/bus-tickets/{orig_slug}-to-{dest_slug}"
        )
        return urls

    dep_rb = dep_date.strftime("%d-%b-%Y")   # e.g. 27-Mar-2026
    urls["RedBus"] = (
        f"https://www.redbus.in/bus-tickets/"
        f"{orig_slug}-to-{dest_slug}"
        f"?onward={dep_rb}"
    )
    return urls


def _urls_cab(d: dict) -> dict:
    """
    Cab URL builder.
    Platforms: Ola · Uber
    Ola: serviceType=p2p for city rides, outstation for intercity.
    Uber: web booking page with pickup pre-filled.
    """
    origin = d.get("origin", "") or ""
    dest   = d.get("destination", "") or ""
    intl   = d.get("_is_international", False)

    oe = urllib.parse.quote_plus(origin)
    de = urllib.parse.quote_plus(dest)

    # Detect if it's a long-distance / outstation ride
    is_outstation = _is_international(origin, dest) if (origin and dest) else False
    ola_service = "outstation" if is_outstation else "p2p"

    urls = {}
    urls["Ola"] = (
        f"https://book.olacabs.com/"
        f"?serviceType={ola_service}"
        f"&pickup={oe}"
        f"&drop={de}"
        f"&pickup_name={oe}"
        f"&drop_name={de}"
    )
    # Uber web — opens ride request page with city context
    urls["Uber"] = (
        f"https://www.uber.com/in/en/ride/"
        f"?pickup={oe}"
        f"&dropoff={de}"
    )
    return urls


# ─────────────────────────────────────────────────────────────
# Confirmation text builder
# ─────────────────────────────────────────────────────────────
def _build_confirmation_text(d: dict) -> str:
    mode     = str(d.get("travel_mode", "transport")).lower().strip()
    mode_name = mode.capitalize() if mode else "Transport"
    trip     = str(d.get("trip_type", "one-way")).lower()
    pax      = d.get("passengers", "1") or "1"
    cls      = d.get("seat_class", "") or ""
    seat     = d.get("seat_pref", "") or ""
    dep_date = _parse_date(d.get("depart_date", ""))
    ret_date = _parse_date(d.get("return_date", ""))

    parts = [
        f"Here is a summary of your booking, Sir.",
        f"{mode_name} from {d.get('origin', '?')} to {d.get('destination', '?')}.",
        f"Departure: {_fmt_date(dep_date)}.",
    ]
    if "round" in trip and ret_date:
        parts.append(f"Return: {_fmt_date(ret_date)}.")
    parts.append(f"Passengers: {pax}.")
    if cls and mode not in ("cab", "taxi", "car", "bus"):
        parts.append(f"Class: {cls.title()}.")
    if seat and seat != "no preference" and mode == "flight":
        parts.append(f"Seat preference: {seat}.")
    parts.append(
        "Shall I open the booking portals? Say yes to proceed, or tell me what to change."
    )
    return " ".join(parts)


# ─────────────────────────────────────────────────────────────
# Mode-specific booking functions — each asks ONLY relevant Qs
# ─────────────────────────────────────────────────────────────

def _book_flight(command: str, prefill_data: dict = None):
    """Handles all flight bookings. Asks: origin, dest, trip type, dates, pax, class, seat pref."""
    Fast_DF_TTS.speak("Initializing flight booking. Let me gather the details.")
    d = prefill_data.copy() if prefill_data else _extract_booking_details(command or "")
    d["travel_mode"] = "flight"

    # Geography check
    origin = d.get("origin", "")
    dest   = d.get("destination", "")
    if origin and dest:
        intl = _is_international(origin, dest)
        d["_is_international"] = intl
    else:
        d["_is_international"] = False

    # Gather missing fields — flight-specific
    if _is_null(d.get("origin")):
        Fast_DF_TTS.speak("Which city or airport will you be departing from?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["origin"] = _clean_entity("departure city or airport", ans)

    if _is_null(d.get("destination")):
        Fast_DF_TTS.speak("What is your destination city or airport?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["destination"] = _clean_entity("destination city or airport", ans)

    # Re-run geography after both confirmed
    if not _is_null(d.get("origin")) and not _is_null(d.get("destination")):
        d["_is_international"] = _is_international(d["origin"], d["destination"])

    if _is_null(d.get("trip_type")):
        Fast_DF_TTS.speak("Is this a one-way journey or a round trip?")
        ans = listen_for_input(20, 1)
        if not ans: return
        d["trip_type"] = "round-trip" if any(w in ans for w in ["round","return","both","back"]) else "one-way"

    if _is_null(d.get("depart_date")):
        Fast_DF_TTS.speak("What is your departure date?")
        ans = listen_for_input(25, 2)
        if not ans: return
        d["depart_date"] = _clean_entity("departure date", ans)

    if "round" in str(d.get("trip_type","")).lower() and _is_null(d.get("return_date")):
        Fast_DF_TTS.speak("And what is your return date?")
        ans = listen_for_input(25, 2)
        if not ans: return
        d["return_date"] = _clean_entity("return date", ans)

    if _is_null(d.get("passengers")):
        Fast_DF_TTS.speak("How many passengers will be traveling?")
        ans = listen_for_input(15, 1)
        if not ans: return
        d["passengers"] = _clean_entity("number of passengers as a digit", ans)

    if _is_null(d.get("seat_class")):
        Fast_DF_TTS.speak("Which class would you prefer? Economy, Business, or First Class?")
        ans = listen_for_input(20, 1)
        if not ans: return
        d["seat_class"] = _clean_entity("seat class", ans)

    if _is_null(d.get("seat_pref")):
        Fast_DF_TTS.speak("Do you have a seat preference? Window, aisle, or no preference?")
        ans = listen_for_input(20, 1)
        if not ans: return
        raw = ans.lower()
        d["seat_pref"] = "window" if "window" in raw else ("aisle" if "aisle" in raw else "no preference")

    if not _confirm_and_proceed(d, _build_confirmation_text(d)):
        return
    urls = _urls_flight(d)
    _open_portals_and_email(urls, d)


def _book_train(command: str, prefill_data: dict = None):
    """Handles all train bookings. Asks: origin, dest, trip type, dates, pax, class. No seat pref."""
    Fast_DF_TTS.speak("Initializing train booking. Let me gather the details.")
    d = prefill_data.copy() if prefill_data else _extract_booking_details(command or "")
    d["travel_mode"] = "train"
    d["_is_international"] = False

    if _is_null(d.get("origin")):
        Fast_DF_TTS.speak("Which city will you be departing from?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["origin"] = _clean_entity("departure city", ans)

    if _is_null(d.get("destination")):
        Fast_DF_TTS.speak("What is your destination city?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["destination"] = _clean_entity("destination city", ans)

    if _is_null(d.get("trip_type")):
        Fast_DF_TTS.speak("Is this a one-way journey or a round trip?")
        ans = listen_for_input(20, 1)
        if not ans: return
        d["trip_type"] = "round-trip" if any(w in ans for w in ["round","return","both","back"]) else "one-way"

    if _is_null(d.get("depart_date")):
        Fast_DF_TTS.speak("What is your departure date?")
        ans = listen_for_input(25, 2)
        if not ans: return
        d["depart_date"] = _clean_entity("departure date", ans)

    if "round" in str(d.get("trip_type","")).lower() and _is_null(d.get("return_date")):
        Fast_DF_TTS.speak("And what is your return date?")
        ans = listen_for_input(25, 2)
        if not ans: return
        d["return_date"] = _clean_entity("return date", ans)

    if _is_null(d.get("passengers")):
        Fast_DF_TTS.speak("How many passengers will be traveling?")
        ans = listen_for_input(15, 1)
        if not ans: return
        d["passengers"] = _clean_entity("number of passengers as a digit", ans)

    if _is_null(d.get("seat_class")):
        Fast_DF_TTS.speak("Which class would you prefer? Sleeper, AC 3-tier, AC 2-tier, or First AC?")
        ans = listen_for_input(20, 1)
        if not ans: return
        d["seat_class"] = _clean_entity("train seat class", ans)

    if not _confirm_and_proceed(d, _build_confirmation_text(d)):
        return
    urls = _urls_train(d)
    _open_portals_and_email(urls, d)


def _book_bus(command: str, prefill_data: dict = None):
    """Handles all bus bookings. Asks: origin, dest, date, pax. No class or seat pref."""
    Fast_DF_TTS.speak("Initializing bus booking. Let me gather the details.")
    d = prefill_data.copy() if prefill_data else _extract_booking_details(command or "")
    d["travel_mode"] = "bus"
    d["trip_type"]   = d.get("trip_type") or "one-way"
    d["_is_international"] = False

    if _is_null(d.get("origin")):
        Fast_DF_TTS.speak("Which city will you be departing from?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["origin"] = _clean_entity("departure city", ans)

    if _is_null(d.get("destination")):
        Fast_DF_TTS.speak("What is your destination city?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["destination"] = _clean_entity("destination city", ans)

    if _is_null(d.get("depart_date")):
        Fast_DF_TTS.speak("What is your travel date?")
        ans = listen_for_input(25, 2)
        if not ans: return
        d["depart_date"] = _clean_entity("travel date", ans)

    if _is_null(d.get("passengers")):
        Fast_DF_TTS.speak("How many passengers will be traveling?")
        ans = listen_for_input(15, 1)
        if not ans: return
        d["passengers"] = _clean_entity("number of passengers as a digit", ans)

    if not _confirm_and_proceed(d, _build_confirmation_text(d)):
        return
    urls = _urls_bus(d)
    _open_portals_and_email(urls, d)


def _book_cab(command: str, prefill_data: dict = None):
    """Handles all cab bookings. Asks: pickup, dropoff only. No dates, no class, no pax."""
    Fast_DF_TTS.speak("Initializing cab booking. Let me get your pickup and drop-off details.")
    d = prefill_data.copy() if prefill_data else _extract_booking_details(command or "")
    d["travel_mode"] = "cab"
    d["trip_type"]   = "one-way"

    if _is_null(d.get("origin")):
        Fast_DF_TTS.speak("What is your pickup location?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["origin"] = _clean_entity("pickup location or address", ans)

    if _is_null(d.get("destination")):
        Fast_DF_TTS.speak("What is your drop-off destination?")
        ans = listen_for_input(25, 1)
        if not ans: return
        d["destination"] = _clean_entity("drop-off location or address", ans)

    # Detect outstation for Ola serviceType
    if not _is_null(d.get("origin")) and not _is_null(d.get("destination")):
        try:
            d["_is_international"] = _is_international(d["origin"], d["destination"])
        except Exception:
            d["_is_international"] = False

    summary = (
        f"Got it, Sir. Cab from {d.get('origin','?')} to {d.get('destination','?')}. "
        "Shall I open Ola and Uber? Say yes to proceed."
    )
    if not _confirm_and_proceed(d, summary):
        return
    urls = _urls_cab(d)
    _open_portals_and_email(urls, d)


# ─────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────
def execute_transport_booking(command: str = None, prefill_data: dict = None):
    """
    Public entry point called by Automation_Brain.py and trip_planner.py.
    Detects travel mode and routes to the correct dedicated booking function.
    """
    print(f"[Transport] execute_transport_booking() CALLED. "
          f"prefill={'YES' if prefill_data else 'NO'}, command={repr(command)[:80]}")
    try:
        _route_to_mode(command=command, prefill_data=prefill_data)
    except Exception:
        import traceback
        print(f"[Transport] UNHANDLED CRASH:\n{traceback.format_exc()}")
        try:
            Fast_DF_TTS.speak(
                "I encountered an unexpected error in transport booking. "
                "Please say Optimus book again to retry."
            )
        except Exception:
            pass


def _route_to_mode(command: str = None, prefill_data: dict = None):
    """
    Detects travel mode from command or prefill_data, then calls the
    correct dedicated function: _book_flight, _book_train, _book_bus, _book_cab.
    If mode is unknown, asks the user.
    """
    # Determine mode
    mode = None

    if prefill_data:
        mode = str(prefill_data.get("travel_mode", "") or "").lower().strip()

    if not mode and command:
        cmd_lower = command.lower()
        if any(w in cmd_lower for w in ["flight", "fly", "plane", "air"]):
            mode = "flight"
        elif any(w in cmd_lower for w in ["train", "rail", "irctc", "railway"]):
            mode = "train"
        elif any(w in cmd_lower for w in ["bus", "coach"]):
            mode = "bus"
        elif any(w in cmd_lower for w in ["cab", "taxi", "uber", "ola", "car", "ride"]):
            mode = "cab"

    if not mode:
        Fast_DF_TTS.speak(
            "Would you like to book a flight, train, bus, or cab?"
        )
        ans = listen_for_input(20, 1)
        if not ans:
            Fast_DF_TTS.speak("No response received. Booking cancelled.")
            return
        ans_lower = ans.lower()
        if any(w in ans_lower for w in ["flight", "fly", "plane", "air"]):
            mode = "flight"
        elif any(w in ans_lower for w in ["train", "rail"]):
            mode = "train"
        elif any(w in ans_lower for w in ["bus", "coach"]):
            mode = "bus"
        elif any(w in ans_lower for w in ["cab", "taxi", "car", "ride", "uber", "ola"]):
            mode = "cab"
        else:
            Fast_DF_TTS.speak("I could not determine the travel mode. Please try again.")
            return

    print(f"[Transport] Mode detected: {mode}")

    if mode == "flight":
        _book_flight(command, prefill_data)
    elif mode == "train":
        _book_train(command, prefill_data)
    elif mode == "bus":
        _book_bus(command, prefill_data)
    elif mode in ("cab", "taxi", "car"):
        _book_cab(command, prefill_data)
    else:
        Fast_DF_TTS.speak(f"Sorry, I do not support booking for {mode} yet.")