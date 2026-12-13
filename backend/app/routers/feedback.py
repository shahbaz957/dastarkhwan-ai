from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_db
from app.models import FeedbackModel, OrderModel


router = APIRouter()


class FeedbackRequest(BaseModel):
    order_id: str
    rating: int
    tags: list[str] = Field(default_factory=list)


class FeedbackPatch(BaseModel):
    status: str


@router.post("/feedback")
def create_feedback(
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not 1 <= payload.rating <= 5:
        raise HTTPException(status_code=422, detail="Rating must be between 1 and 5")
    if db.query(OrderModel).filter(OrderModel.order_id == payload.order_id).first() is None:
        raise HTTPException(status_code=404, detail="Order not found")
    feedback = FeedbackModel(
        order_id=payload.order_id,
        rating=payload.rating,
        tags=payload.tags,
        failure_tags=[],
        status="recorded",
    )
    db.add(feedback)
    db.commit()
    return {
        "id": feedback.id,
        "order_id": feedback.order_id,
        "rating": feedback.rating,
        "tags": feedback.tags or [],
        "failure_tags": feedback.failure_tags or [],
        "status": feedback.status,
    }


@router.get("/admin/feedback", dependencies=[Depends(require_admin)])
def list_admin_feedback(
    rating: int | None = Query(default=None, ge=1, le=5),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(FeedbackModel)
    if rating is not None:
        query = query.filter(FeedbackModel.rating == rating)
    if status:
        query = query.filter(FeedbackModel.status == status)
    rows = query.order_by(FeedbackModel.id.desc()).all()
    return {
        "feedback": [
            {
                "id": row.id,
                "order_id": row.order_id,
                "rating": row.rating,
                "tags": row.tags or [],
                "failure_tags": row.failure_tags or [],
                "status": row.status,
            }
            for row in rows
        ]
    }


@router.patch("/admin/feedback/{feedback_id}", dependencies=[Depends(require_admin)])
def patch_admin_feedback(
    feedback_id: int,
    payload: FeedbackPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if payload.status not in ("recorded", "reviewed", "resolved"):
        raise HTTPException(
            status_code=422, detail="Status must be recorded, reviewed, or resolved"
        )
    row = db.query(FeedbackModel).filter(FeedbackModel.id == feedback_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Feedback not found")
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "order_id": row.order_id,
        "rating": row.rating,
        "tags": row.tags or [],
        "failure_tags": row.failure_tags or [],
        "status": row.status,
    }
