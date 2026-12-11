from typing import TypedDict, Optional, List, Dict, Any

class CartItemState(TypedDict, total=False):
    item_id: str
    name: str
    qty: int
    modifiers: Dict[str, Any]
    selections: Dict[str, Any]
    person_label: Optional[str]
    unit_price: int
    line_total: int

class CartState(TypedDict, total=False):
    items: List[CartItemState]
    subtotal: int
    tax: int
    total: int

class EvaluationState(TypedDict, total=False):
    passed: bool
    mismatches: List[str]

class DastarkhwanAgentState(TypedDict, total=False):
    session_id: str
    reply_text: str
    cart: CartState
    needs_confirmation: bool
    order_id: Optional[str]
    order_status: Optional[str]
    handoff: bool
    handoff_reason: Optional[str]
    clarification_count: int
    eta_minutes: Optional[int]
    scheduled_for: Optional[str]
    recovered_session: bool
    evaluation: EvaluationState
