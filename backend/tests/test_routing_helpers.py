from app.agent.routing_helpers import (
    is_affirmative_confirmation,
    is_correction_during_confirmation,
    wants_confirm_route,
)


def test_affirmative_nahi_bas_sahih():
    msg = "نہیں بس صحیح ہے اب یہی مجھے چاہیے"
    assert is_affirmative_confirmation(msg)
    assert not is_correction_during_confirmation(msg)
    assert wants_confirm_route(
        needs_confirmation=True,
        user_message=msg,
        intent="order",
        llm_intent="cart_action",
    )


def test_correction_remove_item():
    msg = "بریانی ہٹا دو"
    assert not is_affirmative_confirmation(msg)
    assert is_correction_during_confirmation(msg)


def test_confirm_intent_route():
    assert wants_confirm_route(
        needs_confirmation=True,
        user_message="ہاں کنفرم کر دیں",
        intent="confirm",
        llm_intent=None,
    )


def test_plain_nahi_is_correction_not_confirm():
    msg = "نہیں مجھے چکن چاہیے"
    assert not is_affirmative_confirmation(msg)
    assert is_correction_during_confirmation(msg)