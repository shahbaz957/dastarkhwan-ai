from typing import Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import require_admin
from app.db import get_db
from app.tools.admin_tools import run_sales_analytics

router = APIRouter(dependencies=[Depends(require_admin)])

class AnalyticsQuestion(BaseModel):
    question: str

@router.get("/admin/analytics")
def get_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    data = run_sales_analytics(db)
    return {
        "top_dishes": data["top_dishes"],
        "peak_hours": data["peak_hours"],
        "cancellations": data["cancellations"],
        "deal_performance": data["deal_performance"],
        "average_order_value": data["average_order_value"],
        "note": "Aggregates are computed from saved order data via run_sales_analytics tool.",
    }

@router.post("/admin/analytics/query")
def query_analytics(payload: AnalyticsQuestion, db: Session = Depends(get_db)) -> dict[str, Any]:
    q = payload.question.strip()
    text = q.lower()
    data = run_sales_analytics(db, metric=q)
    if any(x in text for x in ("cancel", "cancellation")):
        rows = [{"item_id": "cancellations", "orders": data["cancellations"]}]
        answer = f"There have been {data['cancellations']} cancellations."
    elif "peak" in text or "hour" in text:
        rows = [
            {"item_id": f"{r['hour']}:00", "orders": r["orders"]}
            for r in data["peak_hours"]
        ]
        answer = (
            f"Peak hour is {data['peak_hours'][0]['hour']}:00 with {data['peak_hours'][0]['orders']} orders."
            if data["peak_hours"]
            else "No order data is available yet."
        )
    elif "deal" in text:
        rows = data["deal_performance"]
        answer = (
            f"Top deal is {rows[0]['item_id']} with {rows[0]['orders']} orders."
            if rows
            else "No deal order data is available yet."
        )
    elif "average" in text or "value" in text or "aov" in text:
        rows = [{"item_id": "average_order_value", "orders": data["average_order_value"]}]
        answer = f"Average order value is Rs {data['average_order_value']:,}."
    elif "revenue" in text:
        rows = [{"item_id": "revenue", "orders": data["revenue"]}]
        answer = f"Total revenue is Rs {data['revenue']:,} across {data['valid_orders']} orders."
    elif "combo" in text or "combination" in text:
        rows = [
            {"item_id": ", ".join(r["items"]), "orders": r["orders"]}
            for r in data["popular_combos"]
        ]
        answer = (
            f"Most popular combo: {', '.join(data['popular_combos'][0]['items'])}, "
            f"{data['popular_combos'][0]['orders']} orders."
            if data["popular_combos"]
            else "No combo order data is available yet."
        )
    else:
        rows = data["top_dishes"]
        answer = (
            f"{rows[0]['item_id']} sold most: {rows[0]['orders']} orders."
            if rows
            else "No order data is available yet."
        )
    return {"question": q, "answer": answer, "data": rows}
