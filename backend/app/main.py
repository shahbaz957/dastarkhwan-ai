from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import MenuItemModel

app = FastAPI(title="Dastarkhwan AI Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"ok": True, "mock": False}

@app.get("/db-health")
def db_health(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1")).scalar()
    return {"db_connected": result == 1}

@app.get("/menu")
def get_menu(db: Session = Depends(get_db)):
    db_items = db.query(MenuItemModel).all()
    items = []
    for item in db_items:
        item_dict = {
            "id": item.id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "available": item.available,
            "allergens": item.allergens or [],
            "modifiers": item.modifiers or [],
            "type": item.type or "item",
            "aliases": item.aliases or [],
            "tags": item.tags or [],
            "prep_time_minutes": item.prep_time_minutes
        }
        if item.slots:
            item_dict["slots"] = item.slots
        items.append(item_dict)
    return {"items": items}
