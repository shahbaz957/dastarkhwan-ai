from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import require_admin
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


@router.get("/admin/reservations", dependencies=[Depends(require_admin)])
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


class ReservationPatch(BaseModel):
    status: str | None = None
    date: str | None = None
    time: str | None = None
    party_size: int | None = None


@router.patch("/admin/reservations/{reservation_id}", dependencies=[Depends(require_admin)])
def patch_reservation(
    reservation_id: str,
    payload: ReservationPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    reservation = (
        db.query(ReservationModel)
        .filter(ReservationModel.reservation_id == reservation_id)
        .first()
    )
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found")

    patch = payload.dict(exclude_unset=True)
    if "status" in patch and patch["status"] is not None:
        if patch["status"] not in ("confirmed", "seated", "completed", "cancelled", "no_show"):
            raise HTTPException(status_code=422, detail="Invalid reservation status")
        reservation.status = patch["status"]
    if "date" in patch and patch["date"]:
        reservation.date = patch["date"]
    if "time" in patch and patch["time"]:
        reservation.time = patch["time"]
    if "party_size" in patch and patch["party_size"] is not None:
        if patch["party_size"] < 1:
            raise HTTPException(status_code=422, detail="party_size must be at least 1")
        reservation.party_size = patch["party_size"]
    if "date" in patch or "time" in patch:
        reservation.starts_at = f"{reservation.date}T{reservation.time}:00"
    db.commit()
    db.refresh(reservation)
    return {
        "reservation_id": reservation.reservation_id,
        "name": reservation.name,
        "phone_masked": reservation.phone_masked,
        "date": reservation.date,
        "time": reservation.time,
        "starts_at": reservation.starts_at,
        "party_size": reservation.party_size,
        "status": reservation.status,
    }


@router.delete("/admin/reservations/{reservation_id}", dependencies=[Depends(require_admin)])
def delete_reservation(
    reservation_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    reservation = (
        db.query(ReservationModel)
        .filter(ReservationModel.reservation_id == reservation_id)
        .first()
    )
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found")
    db.delete(reservation)
    db.commit()
    return {"ok": True, "reservation_id": reservation_id}
