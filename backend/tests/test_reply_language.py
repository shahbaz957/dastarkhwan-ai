"""UI 'Agent replies' must drive reply script — voice channel alone must not force Urdu."""

from app.agent.confirm import confirm_node
from app.agent.lang_prefs import wants_urdu_reply


def test_voice_english_reply_language_not_urdu():
    assert (
        wants_urdu_reply(
            {
                "channel": "voice",
                "reply_language": "en",
                "reply_text": "confirm the order",
            }
        )
        is False
    )


def test_voice_without_reply_language_defaults_urdu():
    assert wants_urdu_reply({"channel": "voice", "reply_text": "hello"}) is True


def test_confirm_node_english_voice_reply():
    out = confirm_node(
        {
            "channel": "voice",
            "reply_language": "en",
            "reply_text": "confirm the order please",
            "cart": {"items": [{"qty": 1, "name": "Chicken Biryani"}], "total": 450},
            "eta_minutes": 35,
            "llm_plan": {"intent": "confirm_order"},
        }
    )
    # Interim only — real "confirmed" text comes from save_order after DB write.
    assert out["order_status"] == "placed"
    assert "placing" in out["reply_text"].lower()
    assert "confirmed" not in out["reply_text"].lower()
    assert not any("\u0600" <= ch <= "\u06FF" for ch in out["reply_text"])


def test_route_after_evaluate_uses_evaluation_not_stale_verification():
    from app.agent.graph import _route_after_evaluate

    assert (
        _route_after_evaluate(
            {
                "evaluation": {"passed": True, "mismatches": []},
                "verification": {"passed": False, "mismatches": ["stale"]},
                "handoff": False,
            }
        )
        == "save"
    )
    assert (
        _route_after_evaluate(
            {
                "evaluation": {"passed": False, "mismatches": ["wrong_qty:x"]},
                "verification": {"passed": True, "mismatches": []},
                "handoff": True,
            }
        )
        == "handoff"
    )


def test_route_after_confirm_saves_nonempty_cart():
    """Recovered carts must not go through transcript evaluate (false evaluation_mismatch)."""
    from app.agent.graph import _route_after_confirm

    assert (
        _route_after_confirm(
            {
                "order_status": "placed",
                "cart": [{"item_id": "chicken_biryani", "qty": 1, "line_total": 450}],
                "cart_totals": {"subtotal": 450, "tax": 23, "total": 473},
            }
        )
        == "save"
    )
    assert _route_after_confirm({"order_status": "placed", "cart": []}) == "evaluate"
    assert _route_after_confirm({"order_status": None, "cart": []}) == "finish"


def test_capture_routes_confirm_away_from_recover_loop():
    from app.agent.graph import _route_after_capture, _verify_recovered_cart_node

    assert (
        _route_after_capture(
            {
                "reconnect_event": True,
                "reply_text": "Yes, please confirm the order.",
            }
        )
        == "recovery_verify"
    )
    assert (
        _route_after_capture(
            {"recovery_verification_pending": True, "reconnect_event": True}
        )
        == "recovery_verify"
    )

    out = _verify_recovered_cart_node(
        {
            "reply_text": "Yes, please confirm the order.",
            "reply_language": "en",
            "cart": [{"item_id": "chicken_biryani", "qty": 1, "name": "Chicken Biryani", "line_total": 450}],
            "cart_totals": {"subtotal": 450, "tax": 23, "total": 473},
        }
    )
    assert out["order_status"] == "placed"
    assert "placing" in out["reply_text"].lower()
