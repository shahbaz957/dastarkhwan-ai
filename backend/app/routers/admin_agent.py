from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.agent.admin_multi_agent import get_agent_architecture, run_supervisor_llm
from app.db import get_db
from app.models import HandoffModel, IngredientModel, MenuItemModel
from app.tools.admin_tools import (
    bulk_update_orders,
    check_deal_stock_readiness,
    diagnose_revenue,
    draft_purchase_order_tool,
    find_combo_opportunities,
    forecast_low_stock,
    generate_daily_briefing,
    get_kitchen_load,
    log_stock_adjustment,
    propose_combo_deal,
    propose_multiple_combo_deals,
    publish_deal,
    record_audit_log,
    run_sales_analytics,
    search_orders_or_reservations,
    suggest_missing_aliases,
    summarize_agent_failures,
    summarize_handoff,
    toggle_item_availability,
    track_deal_performance,
    update_menu_item_tool,
)

router = APIRouter(dependencies=[Depends(require_admin)])


class AgentChatRequest(BaseModel):
    message: str
    item_ids: list[str] | None = None
    discount_pct: int = 12


class AgentExecuteRequest(BaseModel):
    action_type: str
    payload: dict[str, Any] = Field(default_factory=dict)


class DealStockCheckRequest(BaseModel):
    item_ids: list[str]
    name: str | None = None
    discount_pct: int = 12


def _match_menu_item(db: Session, text: str) -> MenuItemModel | None:
    lower = text.lower()
    items = db.query(MenuItemModel).all()
    items.sort(key=lambda i: len(i.name), reverse=True)
    for item in items:
        if item.name.lower() in lower or item.id.lower() in lower:
            return item
        for alias in item.aliases or []:
            if alias and alias.lower() in lower:
                return item
    return None


def _match_ingredient(db: Session, text: str) -> IngredientModel | None:
    lower = text.lower()
    ingredients = db.query(IngredientModel).all()
    ingredients.sort(key=lambda i: len(i.name), reverse=True)
    for ing in ingredients:
        if ing.name.lower() in lower or ing.ingredient_id.lower() in lower:
            return ing
    return None


@router.get("/admin/agent/briefing")
def get_daily_briefing(db: Session = Depends(get_db)) -> dict[str, Any]:
    return generate_daily_briefing(db)


@router.get("/admin/agent/architecture")
def admin_agent_architecture(db: Session = Depends(get_db)) -> dict[str, Any]:
    return get_agent_architecture(db)


@router.get("/admin/agent/alias-suggestions")
def get_alias_suggestions(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"suggestions": suggest_missing_aliases(db)}


@router.get("/admin/agent/deals/{deal_id}/performance")
def get_deal_performance(deal_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        return track_deal_performance(db, deal_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/admin/agent/deals/check-stock")
def recheck_deal_stock(
    payload: DealStockCheckRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return propose_combo_deal(
        db,
        item_ids=payload.item_ids,
        target_discount_pct=payload.discount_pct,
        name=payload.name,
    )


@router.post("/admin/agent/chat")
def admin_agent_chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    admin_user: str = Depends(require_admin),
) -> dict[str, Any]:
    """Supervisor routes the admin message to a specialized agent and returns tools + approval card."""
    text = payload.message.strip()
    lower = text.lower()
    tools_called: list[str] = []
    steps: list[str] = ["Supervisor: analyzing request"]

    # 1. Revenue Booster & Combo Deal Generator (only when asking to create/boost deals or revenue is low)
    wants_deal_creation = any(
        verb in lower for verb in ("make", "create", "suggest", "propose", "build", "generate", "banao", "binao")
    ) and any(noun in lower for noun in ("deal", "combo", "offer", "bundle", "discount"))
    wants_revenue_boost = any(
        phrase in lower
        for phrase in (
            "sales down",
            "boost sales",
            "boost revenue",
            "increase revenue",
            "revenue is down",
            "revenue is low",
            "revenue is not good",
            "not good",
            "zyada bik",
            "zyada khareed",
            "make combo",
            "make deal",
            "make deals",
            "make offer",
        )
    )
    if wants_deal_creation or wants_revenue_boost:
        steps.append("Routing to Revenue Booster Agent")
        diagnosis = diagnose_revenue(db)
        tools_called.append("diagnose_revenue")
        opp = find_combo_opportunities(db)
        tools_called.append("find_combo_opportunities")
        if payload.item_ids:
            single = propose_combo_deal(
                db,
                item_ids=payload.item_ids,
                target_discount_pct=payload.discount_pct,
            )
            single["strategy"] = "Custom Combo"
            proposals = [single]
        else:
            proposals = propose_multiple_combo_deals(
                db,
                target_discount_pct=payload.discount_pct,
            )
        deal = proposals[0]
        tools_called.extend(["propose_combo_deal", "check_deal_stock_readiness"])
        steps.append(
            f"Prepared {len(proposals)} combo option(s) — "
            + (
                "ready for admin selection & approval"
                if deal.get("ready_to_publish")
                else "some items need stock check"
            )
        )
        if len(proposals) > 1:
            reply = (
                f"Diagnosis: {diagnosis['reasons'][0]} "
                f"I prepared {len(proposals)} combo options — one focused on your **best-selling dishes** "
                "and one pairing a popular dish with a **slower-moving item**. Select your preferred option below to approve and publish."
            )
        elif deal.get("ready_to_publish"):
            reply = (
                f"Diagnosis: {diagnosis['reasons'][0]} "
                f"I prepared '{deal['name']}' at Rs. {deal['deal_price']} "
                f"(normal Rs. {deal['normal_price']}, save {deal['discount_pct']}%). "
                "All ingredients are in stock. Review and click Approve & Publish Deal."
            )
        else:
            blockers = (deal.get("stock_readiness") or {}).get("blockers") or []
            blocker_msg = "; ".join(b["message"] for b in blockers) if blockers else "Stock check failed."
            reply = (
                f"I drafted '{deal.get('name', 'Combo Deal')}', but paused publishing because of stock issues: "
                f"{blocker_msg} Add stock, draft a purchase order, or swap the item below."
            )
        pending_action = {
            "action_type": "publish_deal",
            "label": (
                f"Approve & Publish '{deal['name']}' (Rs. {deal['deal_price']})"
                if deal.get("ready_to_publish")
                else f"Publish '{deal.get('name', 'Combo Deal')}' (Blocked — fix stock first)"
            ),
            "payload": deal,
            "blocked": not deal.get("ready_to_publish"),
        }
        return {
            "agent_name": "Revenue Booster",
            "reply": reply,
            "steps": steps,
            "tools_called": tools_called,
            "diagnosis": diagnosis,
            "deal_proposal": deal,
            "deal_proposals": proposals,
            "pending_action": pending_action,
        }

    # 1b. Real LLM Supervisor + Specialist Tool Calling for natural-language questions
    llm_result = run_supervisor_llm(db, message=text, actor=admin_user)
    if llm_result is not None:
        return llm_result

    # 2. Failed AI Chats / QA / Alias Suggestions (deterministic fallback)
    if any(k in lower for k in ("fail", "trace", "mistake", "alias", "bug", "error")):
        steps.append("Routing to Analytics & QA Agent")
        failures = summarize_agent_failures(db)
        aliases = suggest_missing_aliases(db)
        tools_called.extend(["summarize_agent_failures", "suggest_missing_aliases"])
        pending_action = None
        if aliases:
            first = aliases[0]
            pending_action = {
                "action_type": "add_alias",
                "label": f"Add alias '{first['suggested_alias']}' to {first['item_name']}",
                "payload": first,
                "blocked": False,
            }
        reply = (
            f"Found {failures['total_failed']} failed AI conversation trace(s)."
            + (
                f" Breakdown: {failures['by_category']}."
                if failures["by_category"]
                else " No failures logged."
            )
            + (
                f" I also found {len(aliases)} missing alias suggestion(s) you can approve."
                if aliases
                else ""
            )
        )
        return {
            "agent_name": "Analytics & QA",
            "reply": reply,
            "steps": steps,
            "tools_called": tools_called,
            "failures": failures,
            "alias_suggestions": aliases,
            "pending_action": pending_action,
        }

    # 3. Handoffs
    if "handoff" in lower:
        steps.append("Routing to Analytics & QA Agent")
        pending = db.query(HandoffModel).filter(HandoffModel.status == "pending").all()
        tools_called.append("summarize_handoff")
        if not pending:
            return {
                "agent_name": "Analytics & QA",
                "reply": "There are no pending handoff requests right now.",
                "steps": steps,
                "tools_called": tools_called,
            }
        summary = summarize_handoff(db, pending[0].handoff_id)
        return {
            "agent_name": "Analytics & QA",
            "reply": f"{len(pending)} pending handoff(s). Latest: {summary['summary']}",
            "steps": steps,
            "tools_called": tools_called,
            "handoff_summary": summary,
        }

    # 4. Stock Adjustment from chat (e.g. "2 kg chicken wasted")
    if any(k in lower for k in ("waste", "wasted", "stock in", "add stock")):
        steps.append("Routing to Inventory & Purchasing Agent")
        qty_match = re.search(r"(\d+(?:\.\d+)?)", lower)
        ing = _match_ingredient(db, lower)
        if ing and qty_match:
            qty = float(qty_match.group(1))
            action = "wastage" if "waste" in lower else "in"
            tools_called.append("log_stock_adjustment")
            return {
                "agent_name": "Inventory & Purchasing",
                "reply": (
                    f"Ready to record {action} of {qty} {ing.unit} for '{ing.name}' "
                    f"(current stock: {ing.stock} {ing.unit}). Click Approve to apply."
                ),
                "steps": steps,
                "tools_called": tools_called,
                "pending_action": {
                    "action_type": "adjust_stock",
                    "label": f"Apply {action}: {qty} {ing.unit} {ing.name}",
                    "payload": {
                        "ingredient_id": ing.ingredient_id,
                        "action": action,
                        "qty": qty,
                    },
                    "blocked": False,
                },
            }

    # 5. Inventory & Purchase Order
    if any(k in lower for k in ("stock", "inventory", "low", "expir", "purchase order", "po", "restock")):
        steps.append("Routing to Inventory & Purchasing Agent")
        forecast = forecast_low_stock(db)
        tools_called.append("forecast_low_stock")
        want_po = any(k in lower for k in ("purchase", "draft", "po", "restock", "order"))
        pending_action = None
        if want_po and forecast["low_stock"]:
            items = [
                {
                    "ingredient_id": x["ingredient_id"],
                    "name": x["name"],
                    "qty": x["suggested_order_qty"],
                    "unit": x["unit"],
                    "supplier": x["supplier"] or "Default Supplier",
                    "reason": "below safe threshold",
                }
                for x in forecast["low_stock"]
            ]
            tools_called.append("draft_purchase_order")
            pending_action = {
                "action_type": "draft_purchase_order",
                "label": f"Create Draft PO for {len(items)} low-stock item(s)",
                "payload": {"items": items},
                "blocked": False,
            }
        low_names = ", ".join(x["name"] for x in forecast["low_stock"][:5]) or "none"
        exp_names = ", ".join(x["name"] for x in forecast["expired"][:5]) or "none"
        reply = (
            f"Inventory check: {len(forecast['low_stock'])} low-stock ({low_names}), "
            f"{len(forecast['expired'])} expired ({exp_names}), "
            f"{forecast['healthy_count']} healthy ingredient(s)."
        )
        return {
            "agent_name": "Inventory & Purchasing",
            "reply": reply,
            "steps": steps,
            "tools_called": tools_called,
            "inventory": forecast,
            "pending_action": pending_action,
        }

    # 6. Menu availability / price update
    if any(k in lower for k in ("sold out", "khatam", "unavailable", "available", "price")):
        steps.append("Routing to Menu & Pricing Agent")
        item = _match_menu_item(db, lower)
        if item:
            if "price" in lower:
                num = re.search(r"(\d+)", lower)
                if num:
                    new_price = int(num.group(1))
                    tools_called.append("update_menu_item")
                    return {
                        "agent_name": "Menu & Pricing",
                        "reply": f"Ready to change '{item.name}' price from Rs. {item.price} to Rs. {new_price}.",
                        "steps": steps,
                        "tools_called": tools_called,
                        "pending_action": {
                            "action_type": "update_menu_item",
                            "label": f"Update '{item.name}' price to Rs. {new_price}",
                            "payload": {"item_id": item.id, "updates": {"price": new_price}},
                            "blocked": False,
                        },
                    }
            target_avail = not any(k in lower for k in ("sold out", "khatam", "unavailable"))
            tools_called.append("toggle_item_availability")
            return {
                "agent_name": "Menu & Pricing",
                "reply": f"Ready to mark '{item.name}' as {'Available' if target_avail else 'Sold Out'}.",
                "steps": steps,
                "tools_called": tools_called,
                "pending_action": {
                    "action_type": "toggle_availability",
                    "label": f"Mark '{item.name}' {'Available' if target_avail else 'Sold Out'}",
                    "payload": {"item_id": item.id, "available": target_avail},
                    "blocked": False,
                },
            }

    # 7. Kitchen Load & ETA
    if any(k in lower for k in ("kitchen", "queue", "busy", "eta", "delay", "rush")):
        steps.append("Routing to Kitchen Ops Agent")
        load = get_kitchen_load(db)
        tools_called.append("get_kitchen_load")
        bump = load["suggested_eta_bump_minutes"]
        eta_match = re.search(r"\+\s*(\d+)", lower)
        if eta_match:
            bump = int(eta_match.group(1))
        pending_action = None
        if bump > 0 and load["active_orders"] > 0:
            pending_action = {
                "action_type": "bulk_update_orders",
                "label": f"Add +{bump}m ETA to {load['active_orders']} active order(s)",
                "payload": {"eta_delta": bump, "order_ids": load["order_ids"]},
                "blocked": False,
            }
        reply = (
            f"Kitchen has {load['active_orders']} active order(s) "
            f"(avg ETA {load['average_eta_minutes']} min, "
            f"status: {'BUSY' if load['kitchen_busy'] else 'normal'})."
        )
        return {
            "agent_name": "Kitchen Ops",
            "reply": reply,
            "steps": steps,
            "tools_called": tools_called,
            "kitchen": load,
            "pending_action": pending_action,
        }

    # 8. Search orders / reservations
    if any(k in lower for k in ("search", "find", "lookup", "reservation", "booking")):
        steps.append("Routing to Kitchen Ops Agent")
        term = re.sub(r"\b(search|find|lookup|order|orders|reservation|reservations|booking|for)\b", "", lower).strip()
        results = search_orders_or_reservations(db, term or text)
        tools_called.append("search_orders_or_reservations")
        return {
            "agent_name": "Kitchen Ops",
            "reply": f"Found {len(results['orders'])} order(s) and {len(results['reservations'])} reservation(s) matching '{term or text}'.",
            "steps": steps,
            "tools_called": tools_called,
            "search_results": results,
        }

    # Default: Analytics & Daily Briefing
    steps.append("Routing to Analytics & QA Agent")
    briefing = generate_daily_briefing(db)
    analytics = run_sales_analytics(db)
    tools_called.extend(["generate_daily_briefing", "run_sales_analytics"])
    top = analytics["top_dishes"][0]["item_id"] if analytics["top_dishes"] else "none"
    reply = (
        f"{briefing['highlights'][0]} {briefing['highlights'][1]} "
        f"Top dish: {top}. Pending approvals: {briefing['pending_approvals']}."
    )
    return {
        "agent_name": "Analytics & QA",
        "reply": reply,
        "steps": steps,
        "tools_called": tools_called,
        "briefing": briefing,
        "analytics": analytics,
    }


@router.post("/admin/agent/execute")
def admin_agent_execute(
    payload: AgentExecuteRequest,
    db: Session = Depends(get_db),
    admin_user: str = Depends(require_admin),
) -> dict[str, Any]:
    action_type = payload.action_type
    data = payload.payload or {}
    try:
        if action_type == "publish_deal":
            result = publish_deal(db, deal_payload=data, actor=admin_user)
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "draft_purchase_order":
            result = draft_purchase_order_tool(
                db,
                ingredient_id=data.get("ingredient_id"),
                items=data.get("items"),
                actor=admin_user,
            )
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "adjust_stock":
            result = log_stock_adjustment(
                db,
                ingredient_id=str(data["ingredient_id"]),
                action=str(data["action"]),
                qty=float(data["qty"]),
                actor=admin_user,
            )
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "toggle_availability":
            result = toggle_item_availability(
                db,
                item_id=str(data["item_id"]),
                available=bool(data["available"]),
                reason=data.get("reason"),
                actor=admin_user,
            )
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "update_menu_item":
            result = update_menu_item_tool(
                db,
                item_id=str(data["item_id"]),
                updates=dict(data.get("updates") or {}),
                actor=admin_user,
            )
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "bulk_update_orders":
            result = bulk_update_orders(
                db,
                order_ids=data.get("order_ids"),
                eta_delta=data.get("eta_delta"),
                eta_minutes=data.get("eta_minutes"),
                status=data.get("status"),
                actor=admin_user,
            )
            return {"ok": True, "action_type": action_type, "result": result}
        if action_type == "add_alias":
            item = db.query(MenuItemModel).filter(MenuItemModel.id == str(data["item_id"])).first()
            if item is None:
                raise ValueError("Menu item not found")
            alias = str(data["suggested_alias"]).strip()
            existing = list(item.aliases or [])
            before = {"aliases": list(existing)}
            if alias and alias.lower() not in {a.lower() for a in existing}:
                existing.append(alias)
                item.aliases = existing
                record_audit_log(
                    db,
                    actor=admin_user,
                    agent_name="Analytics & QA",
                    tool_name="add_alias",
                    entity_type="menu_item",
                    entity_id=item.id,
                    action="add_alias",
                    summary=f"Added alias '{alias}' to '{item.name}'",
                    before_state=before,
                    after_state={"aliases": existing},
                )
                db.commit()
            return {"ok": True, "action_type": action_type, "result": {"item_id": item.id, "aliases": item.aliases}}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"Missing required field: {exc}") from exc

    raise HTTPException(status_code=422, detail=f"Unsupported action_type: {action_type}")
