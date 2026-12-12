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
    channel: str
    intent: str
    messages: List[Any]
    transcript: List[Dict[str, Any]]
    reply_text: str
    cart: CartState
    needs_confirmation: bool
    order_id: Optional[str]
    order_status: Optional[str]
    handoff: bool
    handoff_reason: Optional[str]
    allergies: List[str]
    interrupted: bool
    clarification_count: int
    pending_item: Optional[str]
    analytics_data: Dict[str, Any]
    reservation_id: Optional[str]
    sold_out_item_id: Optional[str]
    substitution_options: List[Dict[str, Any]]
    order_type: str
    eta_minutes: Optional[int]
    scheduled_for: Optional[str]
    pickup_code: Optional[str]
    start_preparing_at: Optional[str]
    recovered_session: bool
    reconnect_event: bool
    recovery_verification_pending: bool
    evaluation: EvaluationState
