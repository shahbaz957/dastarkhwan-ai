from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import app.models  # Register every model before create_all, including inventory tables.
from app.db import SessionLocal, engine, Base
from app.models import MenuItemModel, IngredientModel, RecipeModel, InventoryAlertModel, OrderModel, OrderItemModel, ReservationModel, SessionModel, AgentTraceModel, PurchaseOrderModel, HandoffModel, FeedbackModel


def _seed_admin_demo_data(db):
    now = datetime.now(timezone.utc)
    today_str = now.date().isoformat()
    tomorrow_str = (now.date() + timedelta(days=1)).isoformat()

    # 1. Orders (placed, preparing, ready_for_pickup, scheduled, picked_up, cancelled)
    demo_orders = [
        {
            "order_id": "ord_demo_101",
            "status": "placed",
            "channel": "web",
            "order_type": "takeaway",
            "pickup_code": "PK-101",
            "customer_name": "Ali Khan",
            "phone_masked": "0300-***1234",
            "eta_minutes": 20,
            "created_at": (now - timedelta(minutes=8)).isoformat(),
            "items": [
                ("chicken_biryani", "Chicken Biryani", 2, 450),
                ("naan", "Naan", 2, 50),
            ],
        },
        {
            "order_id": "ord_demo_102",
            "status": "preparing",
            "channel": "voice",
            "order_type": "takeaway",
            "pickup_code": "PK-102",
            "customer_name": "Fatima Noor",
            "phone_masked": "0321-***4567",
            "eta_minutes": 25,
            "created_at": (now - timedelta(minutes=18)).isoformat(),
            "items": [
                ("chicken_karahi_half", "Chicken Karahi (Half)", 1, 1400),
                ("seekh_kebab", "Seekh Kebab (4 pc)", 1, 700),
                ("naan", "Naan", 4, 50),
            ],
        },
        {
            "order_id": "ord_demo_103",
            "status": "ready_for_pickup",
            "channel": "web",
            "order_type": "pickup",
            "pickup_code": "PK-103",
            "customer_name": "Usman Tariq",
            "phone_masked": "0333-***8910",
            "eta_minutes": 10,
            "scheduled_for": (now + timedelta(minutes=20)).isoformat(),
            "start_preparing_at": (now - timedelta(minutes=10)).isoformat(),
            "created_at": (now - timedelta(hours=1)).isoformat(),
            "items": [
                ("beef_biryani", "Beef Biryani", 2, 550),
            ],
        },
        {
            "order_id": "ord_demo_104",
            "status": "scheduled",
            "channel": "web",
            "order_type": "pickup",
            "pickup_code": "PK-104",
            "customer_name": "Ayesha Raza",
            "phone_masked": "0345-***2211",
            "eta_minutes": 30,
            "scheduled_for": (now + timedelta(hours=2)).isoformat(),
            "start_preparing_at": (now + timedelta(minutes=90)).isoformat(),
            "created_at": (now - timedelta(minutes=30)).isoformat(),
            "items": [
                ("chicken_tikka", "Chicken Tikka", 3, 550),
                ("daal_fry", "Daal Fry", 1, 400),
            ],
        },
        {
            "order_id": "ord_demo_105",
            "status": "picked_up",
            "channel": "web",
            "order_type": "takeaway",
            "pickup_code": "PK-105",
            "customer_name": "Hamza Iqbal",
            "phone_masked": "0301-***7788",
            "eta_minutes": 20,
            "created_at": (now - timedelta(hours=3)).isoformat(),
            "items": [
                ("chicken_biryani", "Chicken Biryani", 3, 450),
                ("chicken_karahi_half", "Chicken Karahi (Half)", 1, 1400),
            ],
        },
        {
            "order_id": "ord_demo_106",
            "status": "cancelled",
            "channel": "web",
            "order_type": "takeaway",
            "pickup_code": "PK-106",
            "customer_name": "Zara Siddiqui",
            "phone_masked": "0312-***9900",
            "eta_minutes": 20,
            "created_at": (now - timedelta(hours=4)).isoformat(),
            "items": [
                ("chicken_tikka", "Chicken Tikka", 1, 550),
            ],
        },
    ]

    for od in demo_orders:
        if db.query(OrderModel).filter(OrderModel.order_id == od["order_id"]).first():
            continue
        subtotal = sum(qty * price for _, _, qty, price in od["items"])
        order = OrderModel(
            order_id=od["order_id"],
            status=od["status"],
            subtotal=subtotal,
            tax=0,
            total=subtotal,
            created_at=od["created_at"],
            channel=od["channel"],
            scheduled_for=od.get("scheduled_for"),
            start_preparing_at=od.get("start_preparing_at"),
            eta_minutes=od["eta_minutes"],
            can_cancel=od["status"] in ("placed", "accepted", "scheduled", "due_soon"),
            can_change=od["status"] in ("placed", "accepted", "scheduled", "due_soon"),
            customer_name=od["customer_name"],
            phone_masked=od["phone_masked"],
            handoff=False,
            evaluation={"passed": True, "mismatches": []},
            order_type=od["order_type"],
            pickup_code=od["pickup_code"],
            status_history=[{"status": od["status"], "timestamp": od["created_at"]}],
        )
        for item_id, name, qty, price in od["items"]:
            order.items.append(
                OrderItemModel(
                    item_id=item_id,
                    name=name,
                    qty=qty,
                    unit_price=price,
                    line_total=qty * price,
                )
            )
        db.add(order)
    db.flush()

    # 2. Reservations
    demo_reservations = [
        ("res_demo_201", "Bilal Ahmed", "0300-***3344", today_str, "20:00", 4, "confirmed"),
        ("res_demo_202", "Zainab Malik", "0321-***5566", today_str, "19:30", 6, "seated"),
        ("res_demo_203", "Hamza Sheikh", "0333-***7788", tomorrow_str, "21:00", 2, "confirmed"),
    ]
    for rid, name, phone, d, t, size, st in demo_reservations:
        if not db.query(ReservationModel).filter(ReservationModel.reservation_id == rid).first():
            db.add(
                ReservationModel(
                    reservation_id=rid,
                    name=name,
                    phone_masked=phone,
                    date=d,
                    time=t,
                    starts_at=f"{d}T{t}:00",
                    party_size=size,
                    status=st,
                )
            )

    # 3. Handoffs
    if not db.query(HandoffModel).filter(HandoffModel.handoff_id == "ho_demo_301").first():
        db.add(
            HandoffModel(
                handoff_id="ho_demo_301",
                session_id="sess_demo_1",
                reason="custom_dietary_request",
                transcript=[
                    "Customer: Mujhe Chicken Karahi bilkul kam mirch mein chahiye aur extra raita",
                    "AI: Let me connect our kitchen staff to confirm this custom spice request.",
                ],
                cart={
                    "items": [
                        {"item_id": "chicken_karahi_half", "name": "Chicken Karahi (Half)", "qty": 1, "line_total": 1400}
                    ],
                    "total": 1400,
                },
                status="pending",
            )
        )
    if not db.query(HandoffModel).filter(HandoffModel.handoff_id == "ho_demo_303").first():
        db.add(
            HandoffModel(
                handoff_id="ho_demo_303",
                session_id="sess_demo_3",
                reason="modify_order_request",
                transcript=[
                    "Customer: Chicken Biryani 4 ki jagah 2 kar dein aur 2 Naan add kar dein",
                    "AI: Connecting to staff to confirm this cart modification.",
                ],
                cart={
                    "items": [
                        {"item_id": "chicken_biryani", "name": "Chicken Biryani", "qty": 4, "line_total": 1800},
                        {"item_id": "naan", "name": "Naan", "qty": 2, "line_total": 100},
                    ],
                    "total": 1900,
                },
                status="pending",
            )
        )
    if not db.query(HandoffModel).filter(HandoffModel.handoff_id == "ho_demo_302").first():
        db.add(
            HandoffModel(
                handoff_id="ho_demo_302",
                session_id="sess_demo_2",
                reason="large_group_order",
                transcript=[
                    "Customer: 10 people ke liye Chicken Biryani + Seekh Kebab chahiye urgent",
                    "AI: Connecting you to kitchen staff to confirm bulk preparation time.",
                ],
                cart={
                    "items": [
                        {"item_id": "chicken_biryani", "name": "Chicken Biryani", "qty": 10, "line_total": 4500},
                        {"item_id": "seekh_kebab", "name": "Seekh Kebab (4 pc)", "qty": 4, "line_total": 2800},
                    ],
                    "total": 7300,
                },
                status="pending",
            )
        )

    # 4. Purchase Orders
    if not db.query(PurchaseOrderModel).filter(PurchaseOrderModel.purchase_order_id == "po_demo_501").first():
        db.add(
            PurchaseOrderModel(
                purchase_order_id="po_demo_501",
                status="draft",
                created_by="agent",
                items=[
                    {
                        "ingredient_id": "yogurt",
                        "name": "Yogurt",
                        "qty": 10,
                        "unit": "kg",
                        "supplier": "Dairy Best",
                        "reason": "proactive weekend stock buffer",
                    }
                ],
                requires_admin_approval=True,
            )
        )
    if not db.query(PurchaseOrderModel).filter(PurchaseOrderModel.purchase_order_id == "po_demo_502").first():
        db.add(
            PurchaseOrderModel(
                purchase_order_id="po_demo_502",
                status="approved",
                created_by="admin",
                items=[
                    {
                        "ingredient_id": "chicken",
                        "name": "Chicken",
                        "qty": 15,
                        "unit": "kg",
                        "supplier": "Fresh Poultry",
                        "reason": "weekend dinner prep",
                    }
                ],
                requires_admin_approval=False,
            )
        )

    # 5. Feedback (only if table is empty)
    if db.query(FeedbackModel).count() == 0:
        db.add_all(
            [
                FeedbackModel(
                    order_id="ord_demo_105",
                    rating=5,
                    tags=["hot_food", "fast_pickup"],
                    failure_tags=[],
                    status="recorded",
                ),
                FeedbackModel(
                    order_id="ord_demo_106",
                    rating=2,
                    tags=["wait_time"],
                    failure_tags=["slow_prep"],
                    status="recorded",
                ),
            ]
        )

    # 6. Agent Traces (only if table is empty)
    if db.query(AgentTraceModel).count() == 0:
        db.add_all(
            [
                AgentTraceModel(
                    session_id="sess_demo_ok",
                    timestamp=(now - timedelta(hours=2)).isoformat(),
                    user_message="2 chicken biryani and 2 naan",
                    agent_reply="Added 2x Chicken Biryani and 2x Naan to your cart (Rs. 1,000).",
                    evaluation={"passed": True},
                    passed=True,
                ),
                AgentTraceModel(
                    session_id="sess_demo_fail_1",
                    timestamp=(now - timedelta(hours=1)).isoformat(),
                    user_message="please give me murgh biryani plate",
                    agent_reply="Sorry, could you clarify which item you want?",
                    evaluation={"failure_category": "wrong_item"},
                    passed=False,
                ),
                AgentTraceModel(
                    session_id="sess_demo_fail_2",
                    timestamp=(now - timedelta(minutes=35)).isoformat(),
                    user_message="karahi half spicy wali chahiye",
                    agent_reply="Did you mean Chicken Karahi Half or Full?",
                    evaluation={"failure_category": "repeated_clarification"},
                    passed=False,
                ),
            ]
        )

def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Load seed_menu.json
        seed_menu_path = Path(__file__).parent.parent.parent / "data" / "seed_menu.json"
        if seed_menu_path.exists():
            data = json.loads(seed_menu_path.read_text())
            items = data.get("items", [])
            for item_data in items:
                item_id = item_data["id"]
                recipe_data = item_data.pop("recipe", None)

                existing = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
                if existing:
                    existing.name = item_data.get("name", existing.name)
                    existing.price = item_data.get("price", existing.price)
                    existing.category = item_data.get("category", existing.category)
                    existing.available = item_data.get("available", existing.available)
                    existing.allergens = item_data.get("allergens", existing.allergens)
                    existing.modifiers = item_data.get("modifiers", existing.modifiers)
                    existing.type = item_data.get("type", existing.type)
                    existing.aliases = item_data.get("aliases", existing.aliases)
                    existing.tags = item_data.get("tags", existing.tags)
                    existing.prep_time_minutes = item_data.get("prep_time_minutes", existing.prep_time_minutes)
                    existing.slots = item_data.get("slots", existing.slots)
                    existing.recipe = recipe_data
                else:
                    new_item = MenuItemModel(
                        id=item_id,
                        name=item_data.get("name"),
                        price=item_data.get("price"),
                        category=item_data.get("category"),
                        available=item_data.get("available", True),
                        allergens=item_data.get("allergens", []),
                        modifiers=item_data.get("modifiers", []),
                        type=item_data.get("type", "item"),
                        aliases=item_data.get("aliases", []),
                        tags=item_data.get("tags", []),
                        prep_time_minutes=item_data.get("prep_time_minutes", 15),
                        recipe=recipe_data,
                        slots=item_data.get("slots", [])
                    )
                    db.add(new_item)

                # Also populate recipes table if recipe exists
                if recipe_data:
                    # Clear existing recipes for this item first to avoid duplicates on re-run
                    db.query(RecipeModel).filter(RecipeModel.item_id == item_id).delete()
                    for r in recipe_data:
                        new_recipe = RecipeModel(
                            item_id=item_id,
                            ingredient_id=r["ingredient_id"],
                            qty=r["qty"]
                        )
                        db.add(new_recipe)

        # Load admin_inventory.json for initial ingredients
        inventory_path = Path(__file__).parent.parent.parent / "contracts" / "fixtures" / "admin_inventory.json"
        if inventory_path.exists():
            inv_data = json.loads(inventory_path.read_text())
            for ing in inv_data.get("ingredients", []):
                ing_id = ing["ingredient_id"]
                existing_ing = db.query(IngredientModel).filter(IngredientModel.ingredient_id == ing_id).first()
                if existing_ing:
                    existing_ing.name = ing.get("name", existing_ing.name)
                    existing_ing.unit = ing.get("unit", existing_ing.unit)
                    existing_ing.stock = ing.get("stock", existing_ing.stock)
                    existing_ing.low_threshold = ing.get("low_threshold", existing_ing.low_threshold)
                    existing_ing.expiry_date = ing.get("expiry_date", existing_ing.expiry_date)
                    existing_ing.supplier = ing.get("supplier", existing_ing.supplier)
                else:
                    new_ing = IngredientModel(
                        ingredient_id=ing_id,
                        name=ing.get("name"),
                        unit=ing.get("unit"),
                        stock=ing.get("stock", 0.0),
                        low_threshold=ing.get("low_threshold", 0.0),
                        expiry_date=ing.get("expiry_date"),
                        supplier=ing.get("supplier")
                    )
                    db.add(new_ing)

        _seed_admin_demo_data(db)
        db.commit()
        print("Database seeded successfully!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    run_seed()
