from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import FeedbackModel, OrderModel


router = APIRouter()


class FeedbackRequest(BaseModel):
    order_id: str
    rating: int
    tags: list[str] = Field(default_factory=list)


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
        "order_id": feedback.order_id,
        "rating": feedback.rating,
        "tags": feedback.tags or [],
        "failure_tags": feedback.failure_tags or [],
        "status": feedback.status,
    }
