from sqlalchemy import Column, String, Integer, Float, Boolean, JSON, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db import Base

# Stores menu items, deals, modifiers, recipes, and slot configurations
class MenuItemModel(Base):
    __tablename__ = "menu_items"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    category = Column(String, nullable=False)
    available = Column(Boolean, default=True, nullable=False)
    allergens = Column(JSON, default=list, nullable=False)
    modifiers = Column(JSON, default=list, nullable=False)
    type = Column(String, default="item", nullable=False)
    aliases = Column(JSON, default=list, nullable=False)
    tags = Column(JSON, default=list, nullable=False)
    prep_time_minutes = Column(Integer, nullable=False)
    recipe = Column(JSON, default=list, nullable=True)
    slots = Column(JSON, default=list, nullable=True)

# Stores customer orders placed through various channels with pricing and status details
class OrderModel(Base):
    __tablename__ = "orders"

    order_id = Column(String, primary_key=True, index=True)
    session_id = Column(String, nullable=True, index=True)
    status = Column(String, nullable=False, default="placed")
    subtotal = Column(Integer, nullable=False, default=0)
    tax = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    created_at = Column(String, nullable=False)
    channel = Column(String, nullable=False, default="web")
    scheduled_for = Column(String, nullable=True)
    start_preparing_at = Column(String, nullable=True)
    eta_minutes = Column(Integer, nullable=True)
    can_cancel = Column(Boolean, default=True, nullable=False)
    can_change = Column(Boolean, default=True, nullable=False)
    customer_name = Column(String, nullable=True)
    phone_masked = Column(String, nullable=True)
    handoff = Column(Boolean, default=False, nullable=False)
    evaluation = Column(JSON, default=dict, nullable=False)
    order_type = Column(String, nullable=False, default="takeaway")
    pickup_code = Column(String, nullable=True)
    status_history = Column(JSON, default=list, nullable=False)
    kitchen_summary = Column(String, nullable=True)

    items = relationship("OrderItemModel", back_populates="order", cascade="all, delete-orphan")

# Stores individual line items belonging to an order
class OrderItemModel(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String, ForeignKey("orders.order_id"), nullable=False)
    item_id = Column(String, nullable=False)
    name = Column(String, nullable=False)
    qty = Column(Integer, nullable=False, default=1)
    modifiers = Column(JSON, default=dict, nullable=False)
    selections = Column(JSON, default=dict, nullable=False)
    person_label = Column(String, nullable=True)
    unit_price = Column(Integer, nullable=False, default=0)
    line_total = Column(Integer, nullable=False, default=0)

    order = relationship("OrderModel", back_populates="items")

# Stores table reservations made by customers
class ReservationModel(Base):
    __tablename__ = "reservations"

    reservation_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone_masked = Column(String, nullable=False)
    date = Column(String, nullable=False)
    time = Column(String, nullable=False)
    starts_at = Column(String, nullable=False)
    party_size = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="confirmed")
    readback = Column(String, nullable=True)

# Stores active chat/voice session state and cart information
class SessionModel(Base):
    __tablename__ = "sessions"

    session_id = Column(String, primary_key=True, index=True)
    cart = Column(JSON, default=dict, nullable=False)
    clarification_count = Column(Integer, default=0, nullable=False)
    handoff = Column(Boolean, default=False, nullable=False)
    handoff_reason = Column(String, nullable=True)
    last_interaction = Column(String, nullable=True)

# Stores evaluation traces and logs for conversational agent interactions
class AgentTraceModel(Base):
    __tablename__ = "agent_traces"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, index=True, nullable=False)
    timestamp = Column(String, nullable=False)
    user_message = Column(Text, nullable=True)
    agent_reply = Column(Text, nullable=True)
    evaluation = Column(JSON, default=dict, nullable=False)
    passed = Column(Boolean, default=True, nullable=False)

# Stores inventory items, stock levels, thresholds, and suppliers
class IngredientModel(Base):
    __tablename__ = "ingredients"

    ingredient_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    unit = Column(String, nullable=False)
    stock = Column(Float, nullable=False, default=0.0)
    low_threshold = Column(Float, nullable=False, default=0.0)
    expiry_date = Column(String, nullable=True)
    supplier = Column(String, nullable=True)

# Stores ingredient requirements for preparing menu items
class RecipeModel(Base):
    __tablename__ = "recipes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_id = Column(String, ForeignKey("menu_items.id"), nullable=False)
    ingredient_id = Column(String, ForeignKey("ingredients.ingredient_id"), nullable=False)
    qty = Column(Float, nullable=False)

# Tracks inventory-driven availability blocks separately from manual menu settings.
class InventoryBlockModel(Base):
    __tablename__ = "inventory_blocks"
    __table_args__ = (UniqueConstraint("menu_item_id", "ingredient_id", name="uq_inventory_block_item_ingredient"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    menu_item_id = Column(String, ForeignKey("menu_items.id"), nullable=False)
    ingredient_id = Column(String, ForeignKey("ingredients.ingredient_id"), nullable=False)
    reason = Column(String, nullable=False)
    prior_available = Column(Boolean, nullable=False, default=True)

# Records ingredient movements for idempotent restoration, daily usage and wastage reports.
class InventoryTransactionModel(Base):
    __tablename__ = "inventory_transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ingredient_id = Column(String, ForeignKey("ingredients.ingredient_id"), nullable=False)
    order_id = Column(String, ForeignKey("orders.order_id"), nullable=True)
    action = Column(String, nullable=False)
    qty = Column(Float, nullable=False)
    created_at = Column(String, nullable=False)

# Stores inventory and expiry alerts generated by the system
class InventoryAlertModel(Base):
    __tablename__ = "inventory_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(String, nullable=False)
    ingredient_id = Column(String, ForeignKey("ingredients.ingredient_id"), nullable=False)
    message = Column(String, nullable=False)
    suggested_order_qty = Column(Float, nullable=True)
    unit = Column(String, nullable=True)
    expiry_date = Column(String, nullable=True)

# Stores purchase orders created for restocking ingredients
class PurchaseOrderModel(Base):
    __tablename__ = "purchase_orders"

    purchase_order_id = Column(String, primary_key=True, index=True)
    status = Column(String, nullable=False, default="draft")
    created_by = Column(String, nullable=False, default="agent")
    items = Column(JSON, default=list, nullable=False)
    requires_admin_approval = Column(Boolean, default=True, nullable=False)

# Stores customer-to-staff handoff requests and moderation actions
class HandoffModel(Base):
    __tablename__ = "handoffs"

    handoff_id = Column(String, primary_key=True, index=True)
    session_id = Column(String, nullable=False)
    reason = Column(String, nullable=False)
    transcript = Column(JSON, default=list, nullable=False)
    cart = Column(JSON, default=dict, nullable=False)
    status = Column(String, nullable=False, default="pending")
    action = Column(String, nullable=True)
    resumed = Column(Boolean, default=False, nullable=False)
    reply_text = Column(String, nullable=True)

# Stores customer feedback ratings and failure tags for completed orders
class FeedbackModel(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String, ForeignKey("orders.order_id"), nullable=False)
    rating = Column(Integer, nullable=False)
    tags = Column(JSON, default=list, nullable=False)
    failure_tags = Column(JSON, default=list, nullable=False)
    status = Column(String, nullable=False, default="recorded")


# Stores audit records for admin and AI agent actions, enabling 1-click undo.
class AdminAuditLogModel(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor = Column(String, nullable=False, default="admin")
    agent_name = Column(String, nullable=True)
    tool_name = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=True)
    action = Column(String, nullable=False)
    summary = Column(String, nullable=False)
    before_state = Column(JSON, default=dict, nullable=True)
    after_state = Column(JSON, default=dict, nullable=True)
    undone = Column(Boolean, default=False, nullable=False)
    created_at = Column(String, nullable=False)
