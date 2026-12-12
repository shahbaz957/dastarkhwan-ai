from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re
from sqlalchemy.orm import Session
from app.models import ReservationModel

def normalize_reservation_time(date_str: str, time_str: str) -> tuple[str, str, str, str]:
    """
    Normalizes natural language date and time expressions (e.g. 'kal', 'aaj', 'raat 8 baje')
    into ISO date, time, and conversational readback text.
    """
    now = datetime.now(ZoneInfo("Asia/Karachi"))

    target_date = now.date()
    d_lower = (date_str or "").strip().lower()

    if "kal" in d_lower or "tomorrow" in d_lower:
        target_date = now.date() + timedelta(days=1)
    elif "parson" in d_lower:
        target_date = now.date() + timedelta(days=2)
    elif "aaj" in d_lower or "today" in d_lower:
        target_date = now.date()
    else:
        # Try parsing YYYY-MM-DD
        try:
            parsed_d = datetime.strptime(date_str, "%Y-%m-%d").date()
            target_date = parsed_d
        except Exception:
            pass

    # Normalize time
    t_lower = (time_str or "").strip().lower()
    hour = 20
    minute = 0

    if "8" in t_lower or "aath" in t_lower or "raat 8" in t_lower or "20:00" in t_lower:
        if "subh" in t_lower or "morning" in t_lower:
            hour = 8
        else:
        # 8 baje usually means 20:00 for dinner if unspecified or night
            hour = 20
    elif "9" in t_lower or "no" in t_lower:
        hour = 21
    elif "7" in t_lower:
        hour = 19
    else:
        # Extract digits if HH:MM
        match = re.search(r"(\d{1,2}):(\d{2})", t_lower)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2))
        else:
            match_h = re.search(r"(\d{1,2})", t_lower)
            if match_h:
                h_val = int(match_h.group(1))
                if h_val < 12 and ("raat" in t_lower or "evening" in t_lower or "shaam" in t_lower or h_val >= 6) and not ("raat" in t_lower and h_val < 6):
                    hour = h_val + 12
                else:
                    hour = h_val

    iso_date = target_date.strftime("%Y-%m-%d")
    iso_time = f"{hour:02d}:{minute:02d}"
    starts_at = f"{iso_date}T{iso_time}:00+05:00"

    day_name = target_date.strftime("%A")
    month_name = target_date.strftime("%B")
    day_num = target_date.day

    time_label = f"raat {hour if hour <= 12 else hour - 12} baje" if hour >= 17 else f"subh {hour} baje"
    readback = f"{day_name} {day_num} {month_name}, {time_label}, confirm?"

    return iso_date, iso_time, starts_at, readback

def book_table(name: str, phone: str, date: str, time: str, party_size: int, db: Session) -> dict:
    """
    Creates a table reservation and returns confirmation details with readback.
    """
    iso_date, iso_time, starts_at, readback = normalize_reservation_time(date, time)

    res_id = f"res_{int(datetime.now().timestamp())}"
    phone_masked = phone[:4] + "-***" + phone[-4:] if len(phone) >= 8 else "0300-***0000"

    reservation = ReservationModel(
        reservation_id=res_id,
        name=name,
        phone_masked=phone_masked,
        date=iso_date,
        time=iso_time,
        starts_at=starts_at,
        party_size=party_size,
        status="confirmed",
        readback=readback
    )

    db.add(reservation)
    db.commit()

    return {
        "reservation_id": res_id,
        "status": "confirmed",
        "starts_at": starts_at,
        "readback": readback
    }
