#!/usr/bin/env python3
"""Run eval/scenarios.json against a running Dastarkhwan backend.

This runner uses only Python's standard library. Run it against a development
database: scenarios that confirm orders, cancel orders, or submit feedback
write to the configured database.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SCENARIOS = REPO_ROOT / "eval" / "scenarios.json"
GREEN = "\033[92m"
RED = "\033[91m"
RESET = "\033[0m"


def api_request(base_url: str, path: str, payload: dict | None = None) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    try:
        with urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
            return {"http_status": response.status, "body": json.loads(body) if body else {}}
    except HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"detail": body}
        return {"http_status": exc.code, "body": parsed}
    except (URLError, TimeoutError) as exc:
        return {"http_status": None, "body": {"error": str(exc)}}


def chat(base_url: str, session_id: str, message: str, interrupted: bool = False) -> dict[str, Any]:
    return api_request(
        base_url,
        "/chat",
        {
            "session_id": session_id,
            "message": message,
            "channel": "text",
            "interrupted": interrupted,
        },
    )


def confirmed_test_order(base_url: str, session_id: str) -> tuple[dict, dict]:
    first = chat(base_url, session_id, "ek chicken biryani")
    first_body = first.get("body", {})
    if first.get("http_status") != 200 or not first_body.get("needs_confirmation"):
        return first, {"http_status": None, "body": {"error": "Could not prepare prerequisite order", "response": first}}
    confirmation = chat(base_url, session_id, "yes")
    return first, confirmation


def cart_totals(items: list[dict]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for item in items:
        item_id = item.get("item_id", "")
        totals[item_id] = totals.get(item_id, 0) + int(item.get("qty", 1))
    return totals


def compare_expected_cart(expected: list[dict], actual_cart: dict) -> list[str]:
    failures: list[str] = []
    actual_items = actual_cart.get("items", []) if isinstance(actual_cart, dict) else []
    expected_counts = cart_totals(expected)
    actual_counts = cart_totals(actual_items)
    if expected_counts != actual_counts:
        failures.append(f"cart item quantities differ: expected {expected_counts}, got {actual_counts}")

    for expected_line in expected:
        item_id = expected_line.get("item_id")
        candidates = [line for line in actual_items if line.get("item_id") == item_id]
        for field in ("modifiers", "selections"):
            wanted = expected_line.get(field)
            if wanted and not any(
                all((line.get(field) or {}).get(key) == value for key, value in wanted.items())
                for line in candidates
            ):
                failures.append(f"{item_id} is missing expected {field}: {wanted}")
    return failures


def check_scenario_behavior(
    scenario: dict,
    responses: list[dict],
    base_url: str,
    session_id: str,
    inventory_before: dict[str, float] | None,
) -> list[str]:
    scenario_id = scenario["id"]
    bodies = [response.get("body", {}) for response in responses]
    last = bodies[-1] if bodies else {}
    all_replies = " ".join(str(body.get("reply_text", "")) for body in bodies).lower()
    failures: list[str] = []

    if scenario_id == "S10" or scenario_id == "S13":
        if not last.get("needs_confirmation") or last.get("order_id"):
            failures.append("vague confirmation should keep confirmation pending and create no order")
    elif scenario_id == "S12":
        if not any(word in all_replies for word in ("clarify", "quantity", "2 naan", "please clarify")):
            failures.append("agent did not ask the customer to clarify the naan quantity")
    elif scenario_id == "S15":
        if "drink" not in all_replies or (last.get("cart") or {}).get("items"):
            failures.append("missing deal drink should be clarified before anything is added")
    elif scenario_id == "S16":
        if not last.get("reservation_id") or not any(
            weekday in all_replies
            for weekday in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        ):
            failures.append("no reservation read-back with a weekday/date was returned")
    elif scenario_id == "S17":
        if not last.get("handoff") and not any(word in all_replies for word in ("staff", "limit", "confirm")):
            failures.append("over-limit order was not routed for staff confirmation")
    elif scenario_id == "S19":
        if not last.get("handoff"):
            failures.append("agent did not hand off after repeated failed clarification")
    elif scenario_id == "S20":
        if "cancel" not in all_replies:
            failures.append("placed-order cancellation was not confirmed")
    elif scenario_id == "S21":
        failures.append("scenario asks for chicken burger, which is absent from the supplied menu seed")
    elif scenario_id == "S22":
        if not last.get("recovered_session"):
            failures.append("recovery requires a server restart/reconnect, which this runner does not perform")
    elif scenario_id == "S23":
        if "sold out" not in all_replies and "unavailable" not in all_replies:
            failures.append("seekh kebab was not reported as sold out/unavailable")
        if not any(name in all_replies for name in ("chicken tikka", "karahi")):
            failures.append("no close available substitute was offered")
    elif scenario_id == "S24":
        labels = {line.get("person_label") for line in (last.get("cart") or {}).get("items", [])}
        if len(labels - {None, ""}) < 3:
            failures.append(f"expected three person-labeled cart lines, got {labels}")
    elif scenario_id == "S25":
        if not last.get("scheduled_for") or not re.search(r"\bcode\s+\d{4}\b", all_replies):
            failures.append("scheduled pickup date/time or pickup code is missing from the read-back")
    elif scenario_id == "S26":
        if not any(token in all_replies for token in ("11:00", "23:00", "operating hours", "available between")):
            failures.append("out-of-hours pickup was not rejected with the valid hours")
    elif scenario_id == "S27":
        failures.append("handoff approval/resume needs a staff PATCH action; the chat response does not expose handoff_id")
    elif scenario_id == "S28":
        if last.get("evaluation", {}).get("passed") is not False:
            failures.append("scenario input does not plant a mismatch, so a failing evaluator report was not produced")
    elif scenario_id == "S29":
        if last.get("status") != "recorded":
            failures.append("feedback was not recorded")
    elif scenario_id == "S30":
        if not last.get("reply_text"):
            failures.append("analytics query returned no answer")
    elif scenario_id == "S31":
        after_result = api_request(base_url, "/admin/inventory")
        after_items = after_result.get("body", {}).get("ingredients", [])
        after = {item["ingredient_id"]: float(item["stock"]) for item in after_items}
        if not inventory_before or not any(after.get(key, value) < value for key, value in inventory_before.items()):
            failures.append("inventory stock did not decrease after the confirmed order")
    elif scenario_id == "S32":
        if "sold out" not in all_replies and "unavailable" not in all_replies:
            failures.append("chicken stock is not zero in the configured database, so this precondition was not met")

    return failures


def run_scenario(scenario: dict, base_url: str) -> tuple[bool, dict[str, Any]]:
    scenario_id = scenario["id"]
    session_id = f"eval-{scenario_id.lower()}-{uuid.uuid4().hex[:8]}"
    responses: list[dict] = []
    setup: list[dict] = []
    inventory_before = None

    if scenario_id == "S20":
        setup.extend(confirmed_test_order(base_url, session_id))
    elif scenario_id == "S29":
        setup.extend(confirmed_test_order(base_url, session_id))

    if scenario_id == "S31":
        inventory_result = api_request(base_url, "/admin/inventory")
        inventory_before = {
            item["ingredient_id"]: float(item["stock"])
            for item in inventory_result.get("body", {}).get("ingredients", [])
        }

    if scenario_id == "S29":
        rating_match = re.search(r"\brating\s+(\d)\b", scenario["turns"][0].lower())
        order_id = setup[-1].get("body", {}).get("order_id") if setup else None
        if not order_id:
            responses = [{"http_status": None, "body": {"error": "Feedback prerequisite order was not confirmed"}}]
        else:
            rating = int(rating_match.group(1)) if rating_match else 5
            responses = [api_request(base_url, "/feedback", {"order_id": order_id, "rating": rating, "tags": ["positive"]})]
    else:
        for turn in scenario.get("turns", []):
            responses.append(chat(base_url, session_id, turn, interrupted=(scenario_id == "S21" and len(responses) > 0)))

        # These scenarios explicitly verify effects that occur only after confirmation.
        if scenario_id in ("S25", "S31") and responses:
            last = responses[-1].get("body", {})
            if last.get("needs_confirmation"):
                responses.append(chat(base_url, session_id, "yes"))

    failures: list[str] = []
    for response in responses:
        if response.get("http_status") != 200:
            failures.append(f"HTTP request failed with status {response.get('http_status')}: {response.get('body')}")

    final_body = responses[-1].get("body", {}) if responses else {}
    expected_cart = scenario.get("expected_cart")
    if expected_cart is not None:
        failures.extend(compare_expected_cart(expected_cart, final_body.get("cart", {})))
    expected_total = scenario.get("expected_total")
    if expected_total is not None:
        actual_total = (final_body.get("cart") or {}).get("total")
        if actual_total != expected_total:
            failures.append(f"total differs: expected {expected_total}, got {actual_total}")
    failures.extend(check_scenario_behavior(scenario, responses, base_url, session_id, inventory_before))

    result = {
        "session_id": session_id,
        "expected": {
            "cart": scenario.get("expected_cart"),
            "total": scenario.get("expected_total"),
            "action": scenario.get("expected_action"),
            "behavior": scenario.get("expected_behavior"),
        },
        "setup_responses": setup,
        "turn_responses": responses,
        "failures": failures,
    }
    return not failures, result


def main() -> int:
    parser = argparse.ArgumentParser(description="Run every scenario in eval/scenarios.json against the local backend.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Backend URL (default: %(default)s)")
    parser.add_argument("--scenarios", type=Path, default=DEFAULT_SCENARIOS, help="Path to scenarios.json")
    args = parser.parse_args()

    try:
        scenarios = json.loads(args.scenarios.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read scenarios from {args.scenarios}: {exc}", file=sys.stderr)
        return 2

    health = api_request(args.base_url, "/health")
    if health.get("http_status") != 200:
        print(f"Backend is not reachable at {args.base_url}: {health}", file=sys.stderr)
        return 2

    passed = 0
    failed = 0
    for scenario in scenarios:
        ok, result = run_scenario(scenario, args.base_url)
        mark = f"{GREEN}✓ PASS{RESET}" if ok else f"{RED}✗ FAIL{RESET}"
        print(f"\n{'=' * 88}\n{mark} [{scenario['id']}] {scenario.get('description', '')}\n{'=' * 88}")
        print("EXPECTED:")
        print(json.dumps(result["expected"], ensure_ascii=False, indent=2))
        print("ACTUAL:")
        print(json.dumps({"setup": result["setup_responses"], "turns": result["turn_responses"]}, ensure_ascii=False, indent=2))
        if result["failures"]:
            print("FAILURES:")
            for failure in result["failures"]:
                print(f"  - {failure}")
            failed += 1
        else:
            passed += 1

    total = passed + failed
    summary_color = GREEN if failed == 0 else RED
    print(f"\n{summary_color}RESULT: {passed}/{total} passed, {failed}/{total} failed{RESET}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
