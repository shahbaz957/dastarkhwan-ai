import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Depends

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"), override=True)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db import (
    Base, engine, get_db, ensure_order_schedule_schema,
    ensure_order_session_schema, ensure_inventory_block_schema,
)
import app.models
from app.models import MenuItemModel
from app.agent.graph import build_graph, postgres_checkpointer
from app.ops.inventory import refresh_expiry_alerts
from app.routers.chat import router as chat_router
from app.routers.chat_ws import router as chat_ws_router
from app.routers.orders import router as orders_router
from app.routers.reservations import router as reservations_router
from app.routers.admin import router as admin_router
from app.routers.feedback import router as feedback_router
from app.routers.inventory import router as inventory_router
from app.routers.handoffs import router as handoffs_router
from app.routers.analytics import router as analytics_router
from app.routers.admin_agent import router as admin_agent_router
from app.routers.auth import router as auth_router
from app.routers.voice import router as voice_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_order_schedule_schema()
    ensure_order_session_schema()
    ensure_inventory_block_schema()
    with postgres_checkpointer() as checkpointer:
        app.state.agent_graph = build_graph(checkpointer)
        yield

app = FastAPI(title="Dastarkhwan AI Backend", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(chat_ws_router)
app.include_router(orders_router)
app.include_router(reservations_router)
app.include_router(admin_router)
app.include_router(feedback_router)
app.include_router(inventory_router)
app.include_router(handoffs_router)
app.include_router(analytics_router)
app.include_router(admin_agent_router)
app.include_router(auth_router)
app.include_router(voice_router)

@app.get("/health")
def health_check():
    from app.agent.ordering_agent import ordering_agent_enabled

    tracing = os.getenv("LANGSMITH_TRACING", "").lower() in ("true", "1", "yes")
    has_key = bool(os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY"))
    from app.agent.llm import resolve_llm_config

    return {
        "ok": True,
        "mock": False,
        "ordering_agent": "toolcalling" if ordering_agent_enabled() else "langgraph",
        **resolve_llm_config(),
        "langsmith_tracing_enabled": tracing and has_key,
        "langsmith_agent_id": os.getenv("LANGSMITH_AGENT_ID") or None,
    }

@app.get("/db-health")
def db_health(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1")).scalar()
    return {"db_connected": result == 1}

@app.get("/menu")
def get_menu(db: Session = Depends(get_db)):
    refresh_expiry_alerts(db)
    db.commit()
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
