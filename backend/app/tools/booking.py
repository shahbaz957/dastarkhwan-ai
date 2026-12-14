from datetime import date, datetime, timedelta
from uuid import uuid4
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

    if d_lower in {"kal", "tomorrow"}:
        target_date = now.date() + timedelta(days=1)
    elif d_lower == "parson":
        target_date = now.date() + timedelta(days=2)
    elif d_lower in {"aaj", "today"}:
        target_date = now.date()
    else:
        try:
            target_date = date.fromisoformat(d_lower)
        except ValueError as exc:
            raise ValueError("Date must be YYYY-MM-DD or a supported date keyword.") from exc

    # Normalize time
    t_lower = (time_str or "").strip().lower()
    match = re.fullmatch(r"(?:(raat|shaam|evening|subh|morning)\s*)?(\d{1,2})(?::(\d{2}))?(?:\s*baje)?", t_lower)
    if not match:
        raise ValueError("Time must be HH:MM or a supported hour expression.")
    period, hour_text, minute_text = match.groups()
    hour, minute = int(hour_text), int(minute_text or 0)
    if hour > 23 or minute > 59:
        raise ValueError("Time is outside the valid 24-hour range.")
    if hour < 12 and period in {"raat", "shaam", "evening"}:
        hour += 12
    elif period in {"subh", "morning"} and hour == 12:
        hour = 0
    elif hour < 12 and period is None and hour >= 6:
        hour += 12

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

    res_id = f"res_{uuid4().hex}"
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
