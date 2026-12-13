"""LangChain tools for the ordering agent — code owns cart math and menu truth."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import MenuItemModel
from app.services.confirm_order import EMPTY_CART, place_order_from_cart
from app.services.order_edit import cart_lines_from_order_items, update_order_from_cart
from app.tools.orders import get_order_status
from app.tools.availability import check_availability
from app.tools.cart import add_to_cart, update_cart
from app.tools.eta import estimate_eta
from app.tools.search_menu import search_menu
from app.tools.totals import calculate_total


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _resolve_slots_for_llm(
    slots: list[dict[str, Any]] | None,
    menu_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]] | None:
    """Expand deal slot item_ids to human-readable names for the LLM."""
    if not slots:
        return None
    out: list[dict[str, Any]] = []
    for slot in slots:
        choices_out: list[dict[str, Any]] = []
        for choice in slot.get("choices") or []:
            item_id = choice.get("item_id")
            ref = menu_map.get(item_id) or {}
            choices_out.append(
                {
                    "item_id": item_id,
                    "name": ref.get("name") or item_id,
                    "price_delta": int(choice.get("price_delta") or 0),
                }
            )
        out.append(
            {
                "slot_id": slot.get("slot_id"),
                "label": slot.get("label"),
                "required": bool(slot.get("required")),
                "choices": choices_out,
            }
        )
    return out


def _menu_item_for_llm(
    item: MenuItemModel | dict[str, Any],
    menu_map: dict[str, dict[str, Any]],
    *,
    include_modifiers: bool = False,
) -> dict[str, Any]:
    """Serialize a menu row for list/search/get_menu_item tool output."""
    if isinstance(item, MenuItemModel):
        row: dict[str, Any] = {
            "id": item.id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "type": item.type or "item",
            "available": item.available,
        }
        slots = item.slots
        modifiers = item.modifiers
    else:
        row = {
            "id": item["id"],
            "name": item["name"],
            "price": item["price"],
            "category": item.get("category"),
            "type": item.get("type") or "item",
            "available": item.get("available", True),
        }
        slots = item.get("slots")
        modifiers = item.get("modifiers")

    resolved = _resolve_slots_for_llm(slots, menu_map)
    if resolved:
        row["slots"] = resolved
    if include_modifiers and modifiers:
        row["modifiers"] = modifiers
    return row


def _menu_dict(db: Session) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in db.query(MenuItemModel).all():
        out[item.id] = {
            "id": item.id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "available": item.available,
            "allergens": item.allergens or [],
            "modifiers": item.modifiers or [],
            "type": item.type or "item",
            "aliases": item.aliases or [],
            "slots": item.slots,
            "prep_time_minutes": item.prep_time_minutes,
        }
    return out


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def resolve_menu_item(query: str, db: Session) -> dict[str, Any]:
    """Resolve a spoken/typed dish name to a menu id, or ask for clarification."""
    q = _normalize(query)
    if not q:
        return {"ok": False, "error": "Empty item name", "clarify": None}

    # Ambiguous generics — force clarify before guessing.
    if re.search(r"\bbiryani\b|بریانی", q) and not any(
        k in q for k in ("chicken", "beef", "چکن", "بیف", "deal")
    ):
        return {
            "ok": False,
            "clarify": "biryani",
            "message": "Chicken biryani or beef biryani?",
            "options": ["chicken_biryani", "beef_biryani"],
        }
    if re.search(r"\bkarahi\b|\bkarhai\b|کڑاہی", q) and not any(
        k in q for k in ("half", "full", "aadhi", "poori", "آدھی", "پوری", "ہاف", "فل")
    ):
        return {
            "ok": False,
            "clarify": "karahi",
            "message": "Half karahi or full karahi?",
            "options": ["chicken_karahi_half", "chicken_karahi_full"],
        }

    # Prefer exact id / alias hits from search, then scoring.
    hits = search_menu(q, db)
    menu = _menu_dict(db)

    # Direct id
    if q.replace(" ", "_") in menu:
        item = menu[q.replace(" ", "_")]
        return {"ok": True, "item": item}

    # Heuristic expands
    if "chicken biryani" in q or "چکن بریانی" in q:
        item = menu.get("chicken_biryani")
        if item:
            return {"ok": True, "item": item}
    if "beef biryani" in q or "بیف بریانی" in q:
        item = menu.get("beef_biryani")
        if item:
            return {"ok": True, "item": item}
    if ("half" in q or "ہاف" in q or "آدھی" in q) and ("karahi" in q or "کڑاہی" in q):
        item = menu.get("chicken_karahi_half")
        if item:
            return {"ok": True, "item": item}
    if ("full" in q or "فل" in q or "پوری" in q) and ("karahi" in q or "کڑاہی" in q):
        item = menu.get("chicken_karahi_full")
        if item:
            return {"ok": True, "item": item}

    if len(hits) == 1:
        return {"ok": True, "item": hits[0]}
    if len(hits) > 1:
        # Prefer available exact-ish name
        available = [h for h in hits if h.get("available")]
        pool = available or hits
        if len(pool) == 1:
            return {"ok": True, "item": pool[0]}
        return {
            "ok": False,
            "clarify": "choice",
            "message": "Which one did you mean?",
            "options": [{"id": h["id"], "name": h["name"], "price": h["price"]} for h in pool[:6]],
        }

    # Fallback: substring against all names/aliases
    for item in menu.values():
        terms = [item["id"], item["name"], item["id"].replace("_", " "), *(item.get("aliases") or [])]
        if any(q in _normalize(t) or _normalize(t) in q for t in terms if t):
            return {"ok": True, "item": item}

    return {"ok": False, "error": f"No menu item matched '{query}'", "clarify": None}


@dataclass
class OrderingContext:
    db: Session
    session_id: str
    channel: str = "web"
    state: dict[str, Any] = field(default_factory=dict)
    last_order_id: str | None = None
    last_order_status: str | None = None

    @property
    def cart(self) -> dict[str, Any]:
        return self.state.setdefault("cart", dict(EMPTY_CART))

    @cart.setter
    def cart(self, value: dict[str, Any]) -> None:
        self.state["cart"] = value


class ListMenuArgs(BaseModel):
    category: str | None = Field(None, description="Optional category filter, e.g. mains, drinks, sides")


class SearchMenuArgs(BaseModel):
    query: str = Field(..., description="Dish name or keyword to search")


class GetMenuItemArgs(BaseModel):
    item: str = Field(..., description="Menu item id or natural name, e.g. deal 2, chicken biryani")


class AddItemArgs(BaseModel):
    item: str = Field(..., description="Menu item id or natural name, e.g. chicken biryani")
    qty: int = Field(1, description="Quantity to add", ge=1, le=20)
    spice_level: str | None = Field(None, description="mild, medium, or spicy if applicable")
    drink: str | None = Field(
        None, description="For Deal 2: pepsi_345ml, coke_345ml, or sevenup_345ml"
    )


class UpdateItemArgs(BaseModel):
    item: str = Field(..., description="Cart line item id or name")
    qty: int | None = Field(None, description="New quantity; omit when removing")
    remove: bool = Field(False, description="Set true to remove the line")


class ConfirmOrderArgs(BaseModel):
    confirm: bool = Field(True, description="Must be true to place the order")


class BeginOrderEditArgs(BaseModel):
    order_id: str | None = Field(
        None,
        description="Order id to edit (ord_…). Omit to edit the customer's last placed order.",
    )


class EmptyArgs(BaseModel):
    """No-argument tool schema."""


def build_ordering_tools(ctx: OrderingContext) -> list[StructuredTool]:
    def list_menu(category: str | None = None) -> str:
        menu_map = _menu_dict(ctx.db)
        items = []
        for item in ctx.db.query(MenuItemModel).filter(MenuItemModel.available == True).all():  # noqa: E712
            if category and category.lower() not in (item.category or "").lower():
                continue
            items.append(_menu_item_for_llm(item, menu_map))
        return _dump({"count": len(items), "items": items})

    def search_menu_tool(query: str) -> str:
        menu_map = _menu_dict(ctx.db)
        hits = search_menu(query, ctx.db)
        return _dump(
            {
                "query": query,
                "items": [_menu_item_for_llm(h, menu_map, include_modifiers=True) for h in hits],
            }
        )

    def get_menu_item(item: str) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        if not resolved.get("ok"):
            return _dump(resolved)
        menu_map = _menu_dict(ctx.db)
        detail = _menu_item_for_llm(resolved["item"], menu_map, include_modifiers=True)
        return _dump({"ok": True, "item": detail})

    def get_cart() -> str:
        cart = calculate_total(ctx.cart, ctx.db)
        ctx.cart = cart
        eta = estimate_eta(cart.get("items") or [], ctx.db) if cart.get("items") else None
        ctx.state["eta_minutes"] = eta
        ctx.state["needs_confirmation"] = bool(cart.get("items"))
        return _dump({"cart": cart, "eta_minutes": eta, "needs_confirmation": bool(cart.get("items"))})

    def add_item(
        item: str,
        qty: int = 1,
        spice_level: str | None = None,
        drink: str | None = None,
    ) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        if not resolved.get("ok"):
            return _dump(resolved)
        menu_item = resolved["item"]
        item_id = menu_item["id"]
        avail = check_availability(item_id, ctx.db)
        if not avail.get("available"):
            return _dump(
                {
                    "ok": False,
                    "error": f"{menu_item.get('name', item_id)} is sold out",
                    "alternatives": avail.get("alternatives") or [],
                }
            )

        modifiers: dict[str, Any] = {}
        if spice_level:
            modifiers["spice_level"] = spice_level.lower()
        selections: dict[str, Any] = {}
        if menu_item.get("type") == "deal":
            drink_id = None
            if drink:
                d = drink.lower().replace(" ", "_")
                if "pepsi" in d:
                    drink_id = "pepsi_345ml"
                elif "coke" in d or "coca" in d:
                    drink_id = "coke_345ml"
                elif "7" in d or "seven" in d or "sion" in d:
                    drink_id = "sevenup_345ml"
                else:
                    drink_id = d
            if not drink_id:
                return _dump(
                    {
                        "ok": False,
                        "clarify": "drink",
                        "message": "Which drink for the deal — Pepsi, Coke, or 7Up?",
                    }
                )
            selections["drink"] = drink_id

        menu_map = _menu_dict(ctx.db)
        new_cart = add_to_cart(
            ctx.cart,
            item_id=item_id,
            name=menu_item.get("name", item_id),
            unit_price=int(menu_item.get("price", 0) or 0),
            qty=qty,
            modifiers=modifiers or None,
            selections=selections or None,
            menu_items_dict=menu_map,
        )
        evaluation = new_cart.get("evaluation") or {}
        if evaluation.get("passed") is False:
            return _dump({"ok": False, "error": evaluation.get("errors") or evaluation.get("mismatches"), "cart": ctx.cart})
        ctx.cart = calculate_total(new_cart, ctx.db)
        ctx.state["needs_confirmation"] = True
        ctx.state["eta_minutes"] = estimate_eta(ctx.cart.get("items") or [], ctx.db)
        return _dump({"ok": True, "added": {"item_id": item_id, "qty": qty}, "cart": ctx.cart})

    def update_item(item: str, qty: int | None = None, remove: bool = False) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        item_id = None
        if resolved.get("ok"):
            item_id = resolved["item"]["id"]
        else:
            # try match against cart lines by substring
            q = _normalize(item)
            for line in ctx.cart.get("items") or []:
                if q in _normalize(line.get("name", "")) or q in _normalize(line.get("item_id", "")):
                    item_id = line["item_id"]
                    break
        if not item_id:
            return _dump({"ok": False, "error": f"Could not find '{item}' in menu/cart"})

        menu_map = _menu_dict(ctx.db)
        new_cart = update_cart(
            ctx.cart,
            item_id=item_id,
            qty=qty,
            remove=remove,
            menu_items_dict=menu_map,
        )
        evaluation = new_cart.get("evaluation") or {}
        if evaluation.get("passed") is False and (new_cart.get("items") or []):
            # update_cart returns original on validation fail
            pass
        ctx.cart = calculate_total(new_cart, ctx.db)
        ctx.state["needs_confirmation"] = bool(ctx.cart.get("items"))
        ctx.state["eta_minutes"] = (
            estimate_eta(ctx.cart.get("items") or [], ctx.db) if ctx.cart.get("items") else None
        )
        return _dump({"ok": True, "cart": ctx.cart})

    def begin_order_edit(order_id: str | None = None) -> str:
        oid = (
            (order_id or "").strip()
            or ctx.state.get("editing_order_id")
            or ctx.state.get("last_order_id")
            or ctx.state.get("order_id")
            or ctx.last_order_id
        )
        if not oid:
            return _dump({"ok": False, "error": "No order id to edit — ask for the order number."})
        detail, status_code = get_order_status(oid, ctx.db)
        if status_code != 200:
            return _dump({"ok": False, "error": detail.get("error", "Order not found"), "order_id": oid})
        if not detail.get("can_change"):
            return _dump(
                {
                    "ok": False,
                    "error": f"Order {oid} cannot be changed (status {detail.get('status')}).",
                    "order_id": oid,
                }
            )
        cart = calculate_total(
            {
                "items": cart_lines_from_order_items(detail.get("items") or []),
                "subtotal": 0,
                "tax": 0,
                "total": 0,
            },
            ctx.db,
        )
        ctx.cart = cart
        ctx.state["editing_order_id"] = oid
        ctx.state["last_order_id"] = oid
        ctx.state["order_id"] = oid
        ctx.state["order_status"] = detail.get("status")
        ctx.state["needs_confirmation"] = True
        ctx.state["eta_minutes"] = estimate_eta(cart.get("items") or [], ctx.db)
        ctx.last_order_id = oid
        ctx.last_order_status = detail.get("status")
        return _dump(
            {
                "ok": True,
                "editing_order_id": oid,
                "cart": cart,
                "message": "Cart loaded from existing order — change items, then confirm to update the same order id.",
            }
        )

    def confirm_order(confirm: bool = True) -> str:
        if not confirm:
            return _dump({"ok": False, "error": "Confirmation cancelled"})
        editing_id = ctx.state.get("editing_order_id")
        if editing_id:
            result = update_order_from_cart(
                ctx.db,
                order_id=editing_id,
                cart=ctx.cart,
                channel=ctx.channel,
            )
        else:
            result = place_order_from_cart(
                ctx.db,
                cart=ctx.cart,
                channel=ctx.channel,
                customer=ctx.state.get("customer"),
            )
        if not result.get("ok"):
            return _dump(result)
        oid = result["order_id"]
        ctx.last_order_id = oid
        ctx.last_order_status = result["order_status"]
        ctx.state["last_order_id"] = oid
        ctx.state["order_id"] = oid
        ctx.state["order_status"] = result["order_status"]
        ctx.state["eta_minutes"] = result.get("eta_minutes")
        ctx.state["needs_confirmation"] = False
        ctx.state.pop("editing_order_id", None)
        ctx.cart = dict(EMPTY_CART)
        result = {**result, "updated": bool(editing_id)}
        return _dump(result)

    tools = [
        StructuredTool.from_function(
            func=list_menu,
            name="list_menu",
            description=(
                "List available menu items with prices. Deals include slots with choice names. "
                "Call when the customer asks what is on the menu."
            ),
            args_schema=ListMenuArgs,
        ),
        StructuredTool.from_function(
            func=search_menu_tool,
            name="search_menu",
            description=(
                "Search the menu for a dish keyword. Deals include a slots array "
                "(choices with names and optional price_delta)."
            ),
            args_schema=SearchMenuArgs,
        ),
        StructuredTool.from_function(
            func=get_menu_item,
            name="get_menu_item",
            description=(
                "Full details for one menu item by id or spoken name. "
                "Use for deal composition, modifiers, and prices."
            ),
            args_schema=GetMenuItemArgs,
        ),
        StructuredTool.from_function(
            func=lambda: get_cart(),
            name="get_cart",
            description="Show the current cart, totals, and ETA.",
            args_schema=EmptyArgs,
        ),
        StructuredTool.from_function(
            func=add_item,
            name="add_item",
            description="Add a menu item to the cart. Use exact variants (chicken/beef, half/full).",
            args_schema=AddItemArgs,
        ),
        StructuredTool.from_function(
            func=update_item,
            name="update_item",
            description="Change quantity or remove an item from the cart.",
            args_schema=UpdateItemArgs,
        ),
        StructuredTool.from_function(
            func=begin_order_edit,
            name="begin_order_edit",
            description=(
                "Load an existing placed order into the cart for changes. "
                "Always call this before cart edits when the customer wants to change a prior order. "
                "confirm_order then updates the same order id (no new order)."
            ),
            args_schema=BeginOrderEditArgs,
        ),
        StructuredTool.from_function(
            func=confirm_order,
            name="confirm_order",
            description=(
                "Place or update the order after the customer clearly confirms. "
                "If begin_order_edit was used, this updates the same order id."
            ),
            args_schema=ConfirmOrderArgs,
        ),
    ]
    return tools


def tool_map(tools: list[StructuredTool]) -> dict[str, Callable[..., str]]:
    return {t.name: t for t in tools}
