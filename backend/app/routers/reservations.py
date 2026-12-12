from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ReservationModel
from app.tools.booking import book_table
from app.tools.validators import validate_phone


router = APIRouter()


class ReservationRequest(BaseModel):
    name: str
    phone: str
    date: str
    time: str
    party_size: int


@router.post("/reservations")
def create_reservation(
    payload: ReservationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not validate_phone(payload.phone):
        raise HTTPException(status_code=422, detail="Phone must be a valid Pakistani mobile number")
    result = book_table(
        name=payload.name,
        phone=payload.phone,
        date=payload.date,
        time=payload.time,
        party_size=payload.party_size,
        db=db,
    )
    result["readback"] = result["readback"].replace(
        ", confirm?", f", {payload.party_size} guests — confirm?"
    )
    reservation = (
        db.query(ReservationModel)
        .filter(ReservationModel.reservation_id == result["reservation_id"])
        .first()
    )
    if reservation:
        reservation.readback = result["readback"]
        db.commit()
    return result


@router.get("/admin/reservations")
def list_reservations(db: Session = Depends(get_db)) -> dict[str, Any]:
    reservations = db.query(ReservationModel).order_by(ReservationModel.starts_at.asc()).all()
    return {
        "reservations": [
            {
                "reservation_id": reservation.reservation_id,
                "name": reservation.name,
                "phone_masked": reservation.phone_masked,
                "date": reservation.date,
                "time": reservation.time,
                "starts_at": reservation.starts_at,
                "party_size": reservation.party_size,
                "status": reservation.status,
            }
            for reservation in reservations
        ]
    }
