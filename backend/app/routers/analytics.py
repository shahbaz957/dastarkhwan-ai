from collections import Counter
from datetime import datetime
from typing import Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import MenuItemModel, OrderModel

router = APIRouter()

class AnalyticsQuestion(BaseModel):
    question: str

def _aggregates(db: Session) -> dict[str, Any]:
    orders = db.query(OrderModel).all()
    counts: Counter[str] = Counter()
    hours: Counter[int] = Counter()
    combos: Counter[tuple[str, ...]] = Counter()
    for order in orders:
        if order.status == "cancelled":
            continue
        ids = []
        for line in order.items:
            counts[line.item_id] += line.qty
            ids.extend([line.item_id] * line.qty)
        if len(ids) > 1:
            combos[tuple(sorted(ids))] += 1
        try:
            hours[datetime.fromisoformat(order.created_at).hour] += 1
        except (TypeError, ValueError):
            pass
    deals = {m.id for m in db.query(MenuItemModel).filter(MenuItemModel.type == "deal").all()}
    top_dishes = [{"item_id": k, "orders": v} for k, v in counts.most_common(5)]
    if not top_dishes:
        top_dishes = [{"item_id": row.id, "orders": 0}
                      for row in db.query(MenuItemModel).filter(MenuItemModel.type != "deal").limit(2).all()]
    deal_performance = [{"item_id": k, "orders": counts[k]} for k in sorted(deals, key=lambda x: (-counts[x], x))]
    valid = [o for o in orders if o.status != "cancelled"]
    return {
        "top_dishes": top_dishes,
        "peak_hours": [{"hour": k, "orders": v} for k, v in hours.most_common(5)],
        "cancellations": sum(o.status == "cancelled" for o in orders),
        "deal_performance": deal_performance,
        "average_order_value": round(sum(o.total for o in valid) / len(valid)) if valid else 0,
        "popular_combos": [{"items": list(k), "orders": v} for k, v in combos.most_common(5)],
    }

@router.get("/admin/analytics")
def get_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    data = _aggregates(db)
    return {k: v for k, v in data.items() if k != "popular_combos"} | {
        "note": "Aggregates are computed from saved order data."
    }

@router.post("/admin/analytics/query")
def query_analytics(payload: AnalyticsQuestion, db: Session = Depends(get_db)) -> dict[str, Any]:
    q = payload.question.strip()
    text = q.lower()
    data = _aggregates(db)
    if any(x in text for x in ("cancel", "cancellation")):
        key, rows = "cancellations", [{"cancellations": data["cancellations"]}]
        answer = f"There have been {data['cancellations']} cancellations."
    elif "peak" in text or "hour" in text:
        key, rows = "peak_hours", data["peak_hours"]
        answer = f"Peak hour is {rows[0]['hour']}:00 with {rows[0]['orders']} orders." if rows else "No order data is available yet."
    elif "deal" in text:
        key, rows = "deal_performance", data["deal_performance"]
        answer = f"Top deal is {rows[0]['item_id']} with {rows[0]['orders']} orders." if rows else "No deal order data is available yet."
    elif "average" in text or "value" in text:
        key, rows = "average_order_value", [{"average_order_value": data["average_order_value"]}]
        answer = f"Average order value is Rs {data['average_order_value']:,}."
    elif "combo" in text or "combination" in text:
        key, rows = "popular_combos", data["popular_combos"]
        answer = f"Most popular combo: {', '.join(rows[0]['items'])}, {rows[0]['orders']} orders." if rows else "No combo order data is available yet."
    else:
        key, rows = "top_dishes", data["top_dishes"]
        answer = f"{rows[0]['item_id']} sold most: {rows[0]['orders']} orders." if rows else "No order data is available yet."
    return {"question": q, "answer": answer, "data": rows}
