from unittest.mock import Mock

import pytest

from app.tools.booking import book_table, normalize_reservation_time
from app.tools.cart import add_to_cart, update_cart
from app.tools.validators import validate_cart


def test_booking_rejects_invalid_calendar_date():
    with pytest.raises(ValueError):
        normalize_reservation_time("2025-02-30", "20:00")


@pytest.mark.parametrize("bad_time", ["28:00", "8abc", "18:75"])
def test_booking_rejects_malformed_or_out_of_range_time(bad_time):
    with pytest.raises(ValueError):
        normalize_reservation_time("2025-12-14", bad_time)


def test_booking_generates_distinct_reservation_ids():
    ids = {
        book_table("Ali", "03001234567", "2025-12-14", "20:00", 2, Mock())["reservation_id"]
        for _ in range(2)
    }
    assert len(ids) == 2


def test_booking_does_not_match_date_keywords_inside_other_words():
    with pytest.raises(ValueError):
        normalize_reservation_time("not-tomorrowish", "20:00")


def test_cart_validator_rejects_quantity_below_one():
    result = validate_cart(
        {"items": [{"item_id": "x", "name": "X", "qty": 0}], "total": 0},
        {"x": {}},
    )
    assert result["passed"] is False


def test_add_to_cart_rejects_quantity_above_maximum():
    result = add_to_cart({}, "x", "X", 10, qty=21, menu_items_dict={"x": {"name": "X", "price": 10}})
    assert result.get("items", []) == []
    assert result["evaluation"]["passed"] is False


def test_update_cart_rejects_quantity_above_maximum():
    cart = {"items": [{"item_id": "x", "name": "X", "qty": 1, "unit_price": 10, "line_total": 10}]}
    result = update_cart(cart, item_index=0, qty=21, menu_items_dict={"x": {"name": "X"}})
    assert result["items"][0]["qty"] == 1
    assert result["evaluation"]["passed"] is False
