"""Multi-agent Supervisor and Specialist Tool-Calling Registry for the Admin Panel.

Defines five specialist agents, each bound only to its own domain @tool functions
with clear docstrings so the LLM knows exactly what each tool does:
1. Kitchen Ops
2. Inventory & Purchasing
3. Menu & Pricing
4. Analytics & QA
5. Revenue Booster
"""

from __future__ import annotations

import json
import os
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.agent.llm import get_llm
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
    publish_deal,
    run_sales_analytics,
    search_orders_or_reservations,
    suggest_missing_aliases,
    summarize_agent_failures,
    summarize_handoff,
    toggle_item_availability,
    track_deal_performance,
    update_menu_item_tool,
)


SPECIALIST_PROMPTS: dict[str, str] = {
    "Kitchen Ops": (
        "You are the Kitchen Ops specialist agent for Dastarkhwan AI. "
        "Use your tools to inspect active kitchen load, search orders or reservations, "
        "and prepare bulk ETA or status updates for admin approval."
    ),
    "Inventory & Purchasing": (
        "You are the Inventory & Purchasing specialist agent for Dastarkhwan AI. "
        "Use your tools to forecast low-stock/expired ingredients, draft purchase orders "
        "(always requiring admin approval), and log stock adjustments or wastage."
    ),
    "Menu & Pricing": (
        "You are the Menu & Pricing specialist agent for Dastarkhwan AI. "
        "Use your tools to toggle dish availability (and warn about affected deals) "
        "or update menu prices, prep times, and aliases."
    ),
    "Analytics & QA": (
        "You are the Analytics & QA specialist agent for Dastarkhwan AI. "
        "Use your tools to answer sales/revenue questions, generate daily briefings, "
        "summarize failed customer chats, suggest missing aliases, and summarize handoffs."
    ),
    "Revenue Booster": (
        "You are the Revenue Booster specialist agent for Dastarkhwan AI. "
        "When revenue is low, diagnose why, find combo opportunities, propose a bundle deal, "
        "and ALWAYS verify stock readiness through recipes before allowing publish."
    ),
}


def build_admin_specialist_tools(db: Session, *, actor: str = "admin") -> dict[str, list[Any]]:
    """Build LangChain @tool instances grouped by specialist agent."""

    @tool
    def tool_get_kitchen_load() -> str:
        """Inspect active kitchen orders, average ETA, and whether the kitchen is busy."""
        return json.dumps(get_kitchen_load(db))

    @tool
    def tool_bulk_update_orders(
        order_ids: list[str] | None = None,
        eta_delta: int | None = None,
        status: str | None = None,
    ) -> str:
        """Update ETA or status for one or more active orders with transition validation."""
        return json.dumps(
            bulk_update_orders(
                db, order_ids=order_ids, eta_delta=eta_delta, status=status, actor=actor
            )
        )

    @tool
    def tool_search_orders_or_reservations(query: str) -> str:
        """Search orders and table reservations by customer name, ID, pickup code, or status."""
        return json.dumps(search_orders_or_reservations(db, query))

    @tool
    def tool_forecast_low_stock() -> str:
        """Forecast low-stock and expired ingredients using thresholds and recent order usage."""
        return json.dumps(forecast_low_stock(db))

    @tool
    def tool_draft_purchase_order(ingredient_id: str | None = None) -> str:
        """Create a draft purchase order for low-stock ingredients (requires admin approval)."""
        return json.dumps(draft_purchase_order_tool(db, ingredient_id=ingredient_id, actor=actor))

    @tool
    def tool_log_stock_adjustment(ingredient_id: str, action: str, qty: float) -> str:
        """Record an inventory movement: action must be 'in', 'out', or 'wastage'."""
        return json.dumps(
            log_stock_adjustment(db, ingredient_id=ingredient_id, action=action, qty=qty, actor=actor)
        )

    @tool
    def tool_toggle_item_availability(
        item_id: str, available: bool, reason: str | None = None
    ) -> str:
        """Mark a menu item Available or Sold Out and report any combo deals affected."""
        return json.dumps(
            toggle_item_availability(db, item_id=item_id, available=available, reason=reason, actor=actor)
        )

    @tool
    def tool_update_menu_item(item_id: str, updates: dict[str, Any]) -> str:
        """Update price, prep_time_minutes, aliases, tags, or allergens on a menu item."""
        return json.dumps(update_menu_item_tool(db, item_id=item_id, updates=updates, actor=actor))

    @tool
    def tool_run_sales_analytics(metric: str | None = None) -> str:
        """Compute revenue, average order value, top/slow dishes, peak hours, and popular combos."""
        return json.dumps(run_sales_analytics(db, metric=metric))

    @tool
    def tool_summarize_agent_failures() -> str:
        """Summarize failed customer AI traces grouped by failure_category with recent examples."""
        return json.dumps(summarize_agent_failures(db))

    @tool
    def tool_suggest_missing_aliases() -> str:
        """Analyze failed customer chats to suggest missing Urdu/English aliases for menu items."""
        return json.dumps(suggest_missing_aliases(db))

    @tool
    def tool_summarize_handoff(handoff_id: str) -> str:
        """Summarize a pending customer-to-staff handoff transcript, cart total, and suggested reply."""
        return json.dumps(summarize_handoff(db, handoff_id))

    @tool
    def tool_generate_daily_briefing() -> str:
        """Generate a concise daily restaurant briefing with highlights, warnings, and approval counts."""
        return json.dumps(generate_daily_briefing(db))

    @tool
    def tool_diagnose_revenue() -> str:
        """Diagnose why revenue is low (order volume, average order value, cancellations, slow dishes)."""
        return json.dumps(diagnose_revenue(db))

    @tool
    def tool_find_combo_opportunities() -> str:
        """Find best-seller + slow-dish pairs and check low/expired ingredients for combo creation."""
        return json.dumps(find_combo_opportunities(db))

    @tool
    def tool_check_deal_stock_readiness(item_ids: list[str]) -> str:
        """Verify via recipes and ingredients that every item in a proposed deal is sufficiently stocked."""
        return json.dumps(check_deal_stock_readiness(db, item_ids))

    @tool
    def tool_propose_combo_deal(
        item_ids: list[str] | None = None,
        target_discount_pct: int = 12,
        name: str | None = None,
    ) -> str:
        """Design a combo deal with normal vs deal price, discount %, projected AOV lift, and stock gate."""
        return json.dumps(
            propose_combo_deal(
                db, item_ids=item_ids, target_discount_pct=target_discount_pct, name=name
            )
        )

    @tool
    def tool_publish_deal(deal_payload: dict[str, Any]) -> str:
        """Publish an approved combo deal to the live menu; refuses if any ingredient is low or expired."""
        return json.dumps(publish_deal(db, deal_payload=deal_payload, actor=actor))

    @tool
    def tool_track_deal_performance(deal_id: str) -> str:
        """Track units sold and revenue generated by a published combo deal."""
        return json.dumps(track_deal_performance(db, deal_id))

    return {
        "Kitchen Ops": [
            tool_get_kitchen_load,
            tool_bulk_update_orders,
            tool_search_orders_or_reservations,
        ],
        "Inventory & Purchasing": [
            tool_forecast_low_stock,
            tool_draft_purchase_order,
            tool_log_stock_adjustment,
        ],
        "Menu & Pricing": [
            tool_toggle_item_availability,
            tool_update_menu_item,
        ],
        "Analytics & QA": [
            tool_run_sales_analytics,
            tool_summarize_agent_failures,
            tool_suggest_missing_aliases,
            tool_summarize_handoff,
            tool_generate_daily_briefing,
        ],
        "Revenue Booster": [
            tool_diagnose_revenue,
            tool_find_combo_opportunities,
            tool_check_deal_stock_readiness,
            tool_propose_combo_deal,
            tool_publish_deal,
            tool_track_deal_performance,
        ],
    }


def get_agent_architecture(db: Session) -> dict[str, Any]:
    """Return the multi-agent Supervisor + Specialist hierarchy and every tool's docstring."""
    grouped = build_admin_specialist_tools(db)
    return {
        "supervisor": "Supervisor Agent",
        "specialists": [
            {
                "name": name,
                "system_prompt": SPECIALIST_PROMPTS[name],
                "tools": [
                    {
                        "name": t.name,
                        "description": (t.description or "").strip(),
                    }
                    for t in tools
                ],
            }
            for name, tools in grouped.items()
        ],
    }


def _llm_enabled() -> bool:
    if os.getenv("PYTEST_CURRENT_TEST"):
        return False
    flag = os.getenv("ADMIN_AGENT_USE_LLM", "auto").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    return bool(
        os.getenv("GROQ_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("ANTHROPIC_API_KEY")
    )


def _route_specialist_with_llm(llm: Any, message: str) -> str:
    router_prompt = (
        "You are the Supervisor Agent for Dastarkhwan AI restaurant admin panel.\n"
        "Route the admin's message to EXACTLY ONE specialist name from this list:\n"
        "- Kitchen Ops (active orders, completion time/ETA, kitchen load, order status, search orders/reservations)\n"
        "- Inventory & Purchasing (ingredient stock, low stock, expiry, purchase orders, wastage)\n"
        "- Menu & Pricing (dish availability, sold out, prices, prep time, menu edits)\n"
        "- Analytics & QA (sales revenue, top dishes, daily briefing, failed AI chats, aliases, handoffs)\n"
        "- Revenue Booster (creating combo deals/bundles to boost low revenue)\n\n"
        "Reply with ONLY the exact specialist name and nothing else."
    )
    res = llm.invoke([SystemMessage(content=router_prompt), HumanMessage(content=message)])
    choice = (getattr(res, "content", "") or "").strip()
    for name in SPECIALIST_PROMPTS:
        if name.lower() in choice.lower():
            return name
    return "Analytics & QA"


def run_supervisor_llm(
    db: Session,
    *,
    message: str,
    actor: str = "admin",
) -> dict[str, Any] | None:
    """Run Supervisor -> Specialist -> Tool Calling loop using the configured LLM."""
    if not _llm_enabled():
        return None
    try:
        llm = get_llm()
    except Exception:
        return None

    try:
        specialist_name = _route_specialist_with_llm(llm, message)
        # Let the dedicated Revenue Booster handler build the interactive deal + stock-gate card
        if specialist_name == "Revenue Booster":
            return None

        grouped = build_admin_specialist_tools(db, actor=actor)
        tools = grouped.get(specialist_name, [])
        tools_by_name = {t.name: t for t in tools}
        bound = llm.bind_tools(tools)

        steps = [
            "Supervisor: analyzed admin request",
            f"Supervisor: routed to {specialist_name}",
        ]
        messages: list[Any] = [
            SystemMessage(
                content=(
                    f"{SPECIALIST_PROMPTS[specialist_name]}\n"
                    "Always call your tools to get real database facts before answering. "
                    "Be concise, clear, and list exact IDs, names, numbers, or ETAs from tool results."
                )
            ),
            HumanMessage(content=message),
        ]
        called: list[str] = []
        for _ in range(4):
            ai_msg = bound.invoke(messages)
            messages.append(ai_msg)
            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                steps.append(f"{specialist_name}: prepared final answer")
                reply = (getattr(ai_msg, "content", "") or "").strip()
                if not reply:
                    return None
                return {
                    "agent_name": specialist_name,
                    "reply": reply,
                    "steps": steps,
                    "tools_called": called,
                }
            for tc in tool_calls:
                tname = tc["name"]
                fn = tools_by_name.get(tname)
                called.append(tname)
                steps.append(f"{specialist_name}: calling {tname}")
                try:
                    output = fn.invoke(tc.get("args") or {}) if fn else json.dumps({"error": "Unknown tool"})
                except Exception as exc:
                    output = json.dumps({"error": str(exc)})
                messages.append(ToolMessage(content=str(output), tool_call_id=tc["id"]))
    except Exception:
        return None
    return None
