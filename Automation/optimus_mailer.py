import os
import re
import ssl
import smtplib
import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ─────────────────────────────────────────────────────────────
# !! CONFIGURE THESE TWO VALUES ONCE !!
# ─────────────────────────────────────────────────────────────
SENDER_EMAIL    = "optimustravelpartner@gmail.com"   # Gmail address Optimus sends from
SENDER_APP_PASSWORD = "atnw cwey xkwq znur"        # 16-char Gmail App Password
SMTP_HOST       = "smtp.gmail.com"
SMTP_PORT       = 587
SENDER_NAME     = "Optimus AI Assistant"
# ─────────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────────
# Color palette & design tokens (used in HTML templates)
# ─────────────────────────────────────────────────────────────
_C = {
    "bg":        "#0F0F1A",   # deep navy background
    "card":      "#1A1A2E",   # card background
    "accent":    "#4F8EF7",   # electric blue
    "accent2":   "#7C5CBF",   # purple accent
    "gold":      "#F5A623",   # gold highlights
    "green":     "#27AE60",   # confirmed green
    "text":      "#E8E8F0",   # primary text
    "muted":     "#8888A8",   # muted text
    "border":    "#2A2A45",   # subtle border
    "white":     "#FFFFFF",
    "danger":    "#E74C3C",
}


# ─────────────────────────────────────────────────────────────
# HTML template builder — Booking Email
# ─────────────────────────────────────────────────────────────
def _build_booking_html(booking: dict, urls: dict) -> str:
    mode       = str(booking.get("travel_mode","flight")).title()
    origin     = booking.get("origin","—")
    dest       = booking.get("destination","—")
    dep_raw    = booking.get("depart_date","")
    ret_raw    = booking.get("return_date","")
    pax        = booking.get("passengers","1")
    trip_type  = str(booking.get("trip_type","one-way")).title()
    seat_cls   = booking.get("seat_class","Economy").title()
    seat_pref  = booking.get("seat_pref","No preference").title()
    now_str    = datetime.datetime.now().strftime("%B %d, %Y at %I:%M %p")

    mode_icons = {
        "Flight":"✈️","Train":"🚂","Bus":"🚌","Cab":"🚖","Taxi":"🚖","Car":"🚗"
    }
    icon = mode_icons.get(mode,"✈️")

    # Build portal cards
    portal_cards = ""
    for name, url in urls.items():
        if name == "Google Search":
            continue
        portal_cards += f"""
        <a href="{url}" style="text-decoration:none;">
          <div style="
            background:{_C['card']};
            border:1px solid {_C['border']};
            border-left:3px solid {_C['accent']};
            border-radius:8px;
            padding:14px 18px;
            margin:8px 0;
            display:flex;
            justify-content:space-between;
            align-items:center;
          ">
            <span style="color:{_C['text']};font-size:15px;font-weight:500;">{name}</span>
            <span style="
              background:{_C['accent']};
              color:{_C['white']};
              padding:5px 14px;
              border-radius:20px;
              font-size:12px;
              font-weight:600;
            ">SEARCH →</span>
          </div>
        </a>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Optimus — Transport Booking Summary</title>
</head>
<body style="
  margin:0;padding:0;
  background:{_C['bg']};
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  color:{_C['text']};
">
<table width="100%" cellpadding="0" cellspacing="0" style="background:{_C['bg']};padding:30px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">

  <!-- HEADER -->
  <tr><td style="
    background:linear-gradient(135deg, {_C['accent2']} 0%, {_C['accent']} 100%);
    border-radius:16px 16px 0 0;
    padding:36px 40px;
    text-align:center;
  ">
    <div style="font-size:48px;margin-bottom:8px;">{icon}</div>
    <h1 style="margin:0;font-size:26px;font-weight:700;color:{_C['white']};letter-spacing:-0.5px;">
      Transport Booking Summary
    </h1>
    <p style="margin:8px 0 0;font-size:14px;color:rgba(255,255,255,0.75);">
      Prepared by Optimus AI &nbsp;•&nbsp; {now_str}
    </p>
  </td></tr>

  <!-- ROUTE BANNER -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    padding:28px 40px;
    text-align:center;
  ">
    <div style="display:flex;align-items:center;justify-content:center;gap:16px;">
      <div>
        <div style="font-size:22px;font-weight:700;color:{_C['white']};">{origin}</div>
        <div style="font-size:12px;color:{_C['muted']};margin-top:2px;">DEPARTURE</div>
      </div>
      <div style="font-size:28px;color:{_C['accent']};margin:0 8px;">
        {'✈️' if mode=='Flight' else '→'}
      </div>
      <div>
        <div style="font-size:22px;font-weight:700;color:{_C['white']};">{dest}</div>
        <div style="font-size:12px;color:{_C['muted']};margin-top:2px;">DESTINATION</div>
      </div>
    </div>
    <div style="
      margin-top:20px;
      padding:12px 20px;
      background:{_C['bg']};
      border-radius:8px;
      display:inline-block;
      font-size:13px;
      color:{_C['muted']};
    ">
      {trip_type} &nbsp;·&nbsp; {mode} &nbsp;·&nbsp; {pax} Passenger{'s' if str(pax)!='1' else ''}
    </div>
  </td></tr>

  <!-- DETAILS GRID -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    border-top:none;
    padding:0 40px 28px;
  ">
    <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      {'<td style="width:50%;padding:8px 8px 8px 0;vertical-align:top;">' + _detail_cell("📅 Departure Date", dep_raw or "—") + '</td>'}
      {'<td style="width:50%;padding:8px 0 8px 8px;vertical-align:top;">' + _detail_cell("📅 Return Date", ret_raw if ret_raw else "One-way") + '</td>'}
    </tr>
    <tr>
      {'<td style="padding:8px 8px 8px 0;vertical-align:top;">' + _detail_cell("💺 Class", seat_cls) + '</td>'}
      {'<td style="padding:8px 0 8px 8px;vertical-align:top;">' + _detail_cell("🪟 Seat Preference", seat_pref) + '</td>'}
    </tr>
    </table>
  </td></tr>

  <!-- BOOKING PORTALS -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    border-top:none;
    padding:0 40px 28px;
  ">
    <h2 style="
      font-size:16px;font-weight:600;
      color:{_C['accent']};
      margin:0 0 16px;
      padding-top:20px;
      border-top:1px solid {_C['border']};
    ">
      🔗 Book on these platforms
    </h2>
    {portal_cards}
    <p style="font-size:12px;color:{_C['muted']};margin:16px 0 0;">
      Click any platform above to search with your details pre-filled.
    </p>
  </td></tr>

  <!-- FOOTER -->
  <tr><td style="
    background:{_C['bg']};
    border-radius:0 0 16px 16px;
    padding:24px 40px;
    text-align:center;
  ">
    <p style="margin:0;font-size:13px;color:{_C['muted']};">
      This booking summary was generated by <strong style="color:{_C['accent']};">Optimus AI</strong>.
      <br>Have a safe journey, Sir. ✈️
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""


def _detail_cell(label: str, value: str) -> str:
    return f"""
    <div style="
      background:{_C['bg']};
      border-radius:8px;
      padding:12px 14px;
    ">
      <div style="font-size:11px;color:{_C['muted']};margin-bottom:4px;">{label}</div>
      <div style="font-size:14px;font-weight:600;color:{_C['white']};">{value}</div>
    </div>"""


# ─────────────────────────────────────────────────────────────
# HTML template builder — Trip Plan Email
# ─────────────────────────────────────────────────────────────
def _build_trip_plan_html(trip_plan_text: str, destination: str,
                           arrival: str, departure: str, days: int) -> str:
    now_str = datetime.datetime.now().strftime("%B %d, %Y at %I:%M %p")

    # Parse the trip plan text into day blocks
    day_blocks_html = ""
    current_day_title = ""
    current_day_content = []

    # Color rotation for day cards
    day_colors = [_C['accent'], _C['accent2'], "#27AE60", "#E67E22", "#16A085",
                  "#8E44AD", "#2980B9", "#C0392B", "#1ABC9C", "#D35400"]

    day_num = 0
    for line in trip_plan_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        # Detect day header
        day_match = re.match(r'(Day\s+\d+\s*\([^)]+\))\s*:?', stripped, re.IGNORECASE)
        if day_match:
            # Flush previous day
            if current_day_title:
                color = day_colors[day_num % len(day_colors)]
                day_blocks_html += _day_block(current_day_title,
                                               current_day_content, color, day_num)
                day_num += 1
            current_day_title   = day_match.group(1)
            current_day_content = []
        elif stripped.startswith(("•","-","*")) or stripped.startswith("📍"):
            current_day_content.append(stripped.lstrip("•-* "))
        elif stripped.startswith("Maps:") or "google.com/maps" in stripped:
            url = re.search(r'https?://\S+', stripped)
            if url:
                current_day_content.append(
                    f'<a href="{url.group()}" style="color:#4F8EF7;">📍 View route on Google Maps</a>'
                )
        elif current_day_title and stripped:
            current_day_content.append(stripped)

    # Flush last day
    if current_day_title:
        color = day_colors[day_num % len(day_colors)]
        day_blocks_html += _day_block(current_day_title,
                                       current_day_content, color, day_num)

    # Extract hotel block if present
    hotel_block = ""
    if "RECOMMENDED HOTELS" in trip_plan_text:
        hotel_section = trip_plan_text.split("RECOMMENDED HOTELS")[1]
        hotel_section = hotel_section.split("DAY-BY-DAY ITINERARY")[0].strip()
        hotel_lines   = [
            l.strip() for l in hotel_section.splitlines()
            if l.strip() and not l.strip().startswith("-" * 5)
        ]
        hotel_html = "".join(
            f'<p style="color:{_C["text"]};font-size:14px;margin:6px 0;'
            f'line-height:1.6;">{l}</p>'
            for l in hotel_lines
        )
        hotel_block = f"""
        <tr><td style="
          background:{_C['card']};
          border:1px solid {_C['border']};
          border-top:none;
          padding:24px 40px;
        ">
          <h2 style="font-size:16px;font-weight:600;color:{_C['gold']};margin:0 0 16px;">
            🏨 Recommended Hotels
          </h2>
          {hotel_html}
        </td></tr>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Optimus — Your Trip Plan: {destination}</title>
</head>
<body style="
  margin:0;padding:0;
  background:{_C['bg']};
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  color:{_C['text']};
">
<table width="100%" cellpadding="0" cellspacing="0" style="background:{_C['bg']};padding:30px 0;">
<tr><td align="center">
<table width="620" cellpadding="0" cellspacing="0" style="max-width:620px;width:100%;">

  <!-- HEADER -->
  <tr><td style="
    background:linear-gradient(135deg, #0F3460 0%, {_C['accent2']} 50%, {_C['accent']} 100%);
    border-radius:16px 16px 0 0;
    padding:40px 40px 30px;
    text-align:center;
  ">
    <div style="font-size:52px;margin-bottom:10px;">🌍</div>
    <h1 style="margin:0;font-size:30px;font-weight:700;color:{_C['white']};letter-spacing:-0.5px;">
      Your {days}-Day Trip to {destination}
    </h1>
    <p style="margin:12px 0 0;font-size:15px;color:rgba(255,255,255,0.8);">
      {arrival} &nbsp;→&nbsp; {departure}
    </p>
    <p style="margin:6px 0 0;font-size:13px;color:rgba(255,255,255,0.5);">
      Planned by Optimus AI &nbsp;•&nbsp; {now_str}
    </p>
  </td></tr>

  <!-- TRIP STATS -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    padding:20px 40px;
  ">
    <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td style="text-align:center;padding:0 10px;">
        <div style="font-size:28px;font-weight:700;color:{_C['accent']};">{days}</div>
        <div style="font-size:11px;color:{_C['muted']};margin-top:2px;">DAYS</div>
      </td>
      <td style="text-align:center;padding:0 10px;border-left:1px solid {_C['border']};">
        <div style="font-size:28px;font-weight:700;color:{_C['gold']};">✈️</div>
        <div style="font-size:11px;color:{_C['muted']};margin-top:2px;">JOURNEY</div>
      </td>
      <td style="text-align:center;padding:0 10px;border-left:1px solid {_C['border']};">
        <div style="font-size:28px;font-weight:700;color:{_C['green']};">📍</div>
        <div style="font-size:11px;color:{_C['muted']};margin-top:2px;">MAPS INCLUDED</div>
      </td>
    </tr>
    </table>
  </td></tr>

  <!-- HOTELS (if present) -->
  {hotel_block}

  <!-- ITINERARY HEADER -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    border-top:none;
    padding:20px 40px 8px;
  ">
    <h2 style="font-size:18px;font-weight:600;color:{_C['white']};margin:0;">
      📅 Day-by-Day Itinerary
    </h2>
  </td></tr>

  <!-- DAY BLOCKS -->
  <tr><td style="
    background:{_C['card']};
    border:1px solid {_C['border']};
    border-top:none;
    padding:0 40px 30px;
  ">
    {day_blocks_html}
  </td></tr>

  <!-- FOOTER -->
  <tr><td style="
    background:{_C['bg']};
    border-radius:0 0 16px 16px;
    padding:28px 40px;
    text-align:center;
  ">
    <p style="margin:0 0 8px;font-size:15px;color:{_C['white']};font-weight:600;">
      Have an amazing trip, Sir! 🌟
    </p>
    <p style="margin:0;font-size:13px;color:{_C['muted']};">
      This itinerary was crafted by <strong style="color:{_C['accent']};">Optimus AI</strong>.
      <br>Stay safe and enjoy every moment.
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""


def _day_block(title: str, content: list, color: str, idx: int) -> str:
    items_html = ""
    for item in content:
        # Check if already HTML link
        if item.startswith('<a '):
            items_html += f'<li style="margin:6px 0;font-size:13px;color:{_C["muted"]};list-style:none;padding-left:4px;">{item}</li>'
        else:
            items_html += f'<li style="margin:6px 0;font-size:14px;color:{_C["text"]};line-height:1.5;padding-left:4px;">• {item}</li>'

    return f"""
    <div style="
      border-left:3px solid {color};
      border-radius:0 8px 8px 0;
      background:{_C['bg']};
      margin:12px 0;
      padding:16px 18px;
    ">
      <div style="
        font-size:13px;font-weight:700;
        color:{color};
        margin-bottom:10px;
        text-transform:uppercase;
        letter-spacing:0.5px;
      ">{title}</div>
      <ul style="margin:0;padding:0;">
        {items_html}
      </ul>
    </div>"""


# ─────────────────────────────────────────────────────────────
# Plain-text fallback builder
# ─────────────────────────────────────────────────────────────
def _build_booking_plain(booking: dict, urls: dict) -> str:
    lines = [
        "OPTIMUS — TRANSPORT BOOKING SUMMARY",
        "=" * 40,
        f"Route     : {booking.get('origin')} → {booking.get('destination')}",
        f"Mode      : {booking.get('travel_mode','').title()}",
        f"Trip Type : {booking.get('trip_type','').title()}",
        f"Departure : {booking.get('depart_date','')}",
        f"Return    : {booking.get('return_date','—')}",
        f"Passengers: {booking.get('passengers',1)}",
        f"Class     : {booking.get('seat_class','Economy').title()}",
        "",
        "BOOKING PORTALS:",
    ]
    for name, url in urls.items():
        lines.append(f"  {name}: {url}")
    lines += ["", "Generated by Optimus AI."]
    return "\n".join(lines)


def _build_trip_plan_plain(trip_plan_text: str, destination: str) -> str:
    return (
        f"OPTIMUS — TRIP PLAN: {destination.upper()}\n"
        + "=" * 50 + "\n\n"
        + trip_plan_text
        + "\n\nGenerated by Optimus AI."
    )


# ─────────────────────────────────────────────────────────────
# Core send function
# ─────────────────────────────────────────────────────────────
def _send_email(recipient: str, subject: str,
                html_body: str, plain_body: str) -> bool:
    """
    Sends an email via Gmail SMTP.
    Returns True on success, False on failure.
    """
    if not SENDER_EMAIL or not SENDER_APP_PASSWORD or len(SENDER_APP_PASSWORD.replace(" ", "")) < 10:
        print("[Mailer] Email credentials not configured in optimus_mailer.py")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = f"{SENDER_NAME} <{SENDER_EMAIL}>"
        msg["To"]      = recipient

        msg.attach(MIMEText(plain_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body,  "html",  "utf-8"))

        context = ssl.create_default_context()
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
            server.sendmail(SENDER_EMAIL, recipient, msg.as_string())

        print(f"[Mailer] ✅ Email sent to {recipient}")
        return True

    except smtplib.SMTPAuthenticationError:
        print("[Mailer] ❌ Authentication failed. Check SENDER_EMAIL and SENDER_APP_PASSWORD.")
        return False
    except smtplib.SMTPException as e:
        print(f"[Mailer] ❌ SMTP error: {e}")
        return False
    except Exception as e:
        print(f"[Mailer] ❌ Unexpected error: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────
def send_booking_email(recipient: str, booking: dict,
                       urls: dict, trip_plan: str = None) -> bool:
    """
    Sends a transport booking summary email.
    If trip_plan text is provided, appends the full itinerary.
    """
    dest    = booking.get("destination","Your Destination")
    mode    = str(booking.get("travel_mode","Transport")).title()
    subject = f"✈️ Optimus — Your {mode} to {dest} | Booking Summary"

    html_booking = _build_booking_html(booking, urls)
    plain_booking = _build_booking_plain(booking, urls)

    # If trip plan text is provided, embed it in the same email
    if trip_plan:
        arrival    = booking.get("depart_date","")
        departure  = booking.get("return_date","")
        days       = booking.get("days", 0)
        html_trip  = _build_trip_plan_html(trip_plan, dest, arrival, departure, days)
        plain_trip = _build_trip_plan_plain(trip_plan, dest)

        # Combine: booking first, then plan
        combined_html = html_booking.replace(
            "</body>",
            f'<br><br><hr style="border:1px solid #2A2A45;">'
            f"<br>{html_trip}</body>"
        )
        combined_plain = plain_booking + "\n\n" + "=" * 50 + "\n\n" + plain_trip
        subject = f"✈️ Optimus — {booking.get('days','')} Days in {dest} | Full Package"
    else:
        combined_html  = html_booking
        combined_plain = plain_booking

    return _send_email(recipient, subject, combined_html, combined_plain)


def send_trip_plan_email(recipient: str, trip_data: dict,
                         trip_plan_text: str) -> bool:
    """
    Sends ONLY a trip plan email (no transport booking).
    Called from trip_planner.py after itinerary generation.
    """
    dest    = trip_data.get("destination","Your Trip")
    days    = trip_data.get("days", 0)
    arrival = trip_data.get("arrival_date","")
    depart  = trip_data.get("return_date","")
    subject = f"🌍 Optimus — Your {days}-Day {dest} Itinerary"

    html  = _build_trip_plan_html(trip_plan_text, dest, arrival, depart, days)
    plain = _build_trip_plan_plain(trip_plan_text, dest)

    return _send_email(recipient, subject, html, plain)