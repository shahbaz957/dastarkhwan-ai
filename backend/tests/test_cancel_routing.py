from app.agent.cancel_routing import (
    assistant_awaiting_cancel_confirm,
    should_cancel_placed_order,
    wants_clear_pending_cart,
)


def test_cancel_it_with_empty_cart():
    assert should_cancel_placed_order("cancel it", last_assistant=None, has_cart=False)


def test_yes_after_agent_cancel_prompt():
    last = (
        "Sure! To cancel your order ord_879df6fb9962, please reply with the exact phrase 'Cancel order'."
    )
    assert assistant_awaiting_cancel_confirm(last)
    assert should_cancel_placed_order("yes", last_assistant=last, has_cart=False)
    assert should_cancel_placed_order("cancel it", last_assistant=last, has_cart=False)


def test_yes_without_cancel_context_not_auto_cancel():
    assert not should_cancel_placed_order("yes", last_assistant="Here is your menu.", has_cart=False)


def test_cancel_it_with_pending_cart_and_placed_order():
    assert not wants_clear_pending_cart("cancel it", has_cart=True)
    assert should_cancel_placed_order(
        "cancel it",
        last_assistant=None,
        has_cart=True,
        has_placed_order=True,
    )