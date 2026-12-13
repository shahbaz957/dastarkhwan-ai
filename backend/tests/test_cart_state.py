from app.agent.state import cart_as_payload


def test_cart_list_with_totals():
    state = {
        "cart": [{"item_id": "raita", "qty": 1, "line_total": 120, "unit_price": 120}],
        "cart_totals": {"subtotal": 120, "tax": 6, "total": 126},
    }
    payload = cart_as_payload(state)
    assert len(payload["items"]) == 1
    assert payload["total"] == 126


def test_legacy_dict_cart():
    state = {
        "cart": {
            "items": [{"item_id": "naan", "qty": 2}],
            "subtotal": 100,
            "tax": 5,
            "total": 105,
        }
    }
    payload = cart_as_payload(state)
    assert payload["subtotal"] == 100
    assert len(payload["items"]) == 1