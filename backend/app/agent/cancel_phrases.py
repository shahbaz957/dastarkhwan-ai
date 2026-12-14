"""Exact-phrase cancel detection (shared by graph + toolcalling agent)."""

from __future__ import annotations

import re
import unicodedata


def normalize_cancel_message(message: str) -> str:
    text = unicodedata.normalize("NFKC", message).lower()
    text = "".join(ch for ch in text if not unicodedata.category(ch).startswith("M"))
    words = re.sub(r"[^\w\s]", " ", text).split()
    aliases = {
        "آرڈر": "order",
        "ارڈر": "order",
        "کینسل": "cancel",
        "کنسل": "cancel",
        "منسوخ": "cancel",
        "رد": "cancel",
        "کر": "kar",
        "دو": "do",
        "دیں": "dein",
        "کرو": "karo",
        "کریں": "karein",
        "میرا": "my",
        "پلیز": "please",
        "کارٹ": "cart",
        "خالی": "clear",
        "کرنا": "karna",
        "ہے": "hai",
        "دوں": "doon",
        "چاہتا": "chahta",
        "چاہتی": "chahti",
        "ہوں": "hoon",
        "جی": "ji",
        "ہاں": "haan",
    }
    normalized = " ".join(aliases.get(word, word) for word in words)
    return normalized.removeprefix("please ").removesuffix(" please")


def is_cancel_cart(message: str) -> bool:
    normalized = normalize_cancel_message(message)
    return normalized in {
        "cancel",
        "cancel order",
        "cancel my order",
        "cancel the order",
        "cancel cart",
        "clear cart",
        "order cancel",
        "my order cancel",
        "cart cancel",
        "cart clear",
        "cancel kar do",
        "cancel kar dein",
        "cancel karo",
        "cancel karein",
        "order cancel kar do",
        "order cancel kar dein",
        "order cancel karo",
        "order cancel karein",
        "my order cancel kar do",
        "my order cancel kar dein",
        "mera order cancel kar do",
        "mera order cancel kar dein",
        "order radd kar do",
        "mera order radd kar do",
        "cart clear kar do",
        "cart cancel kar do",
        "cart clear kar dein",
        "cancel karna hai",
        "order cancel karna hai",
        "my order cancel karna hai",
        "mera order cancel karna hai",
        "cancel karna chahta hoon",
        "cancel karna chahti hoon",
        "i want to cancel",
        "i want to cancel my order",
        "haan cancel kar do",
        "ji cancel kar do",
        "yes cancel my order",
        "cancel it",
        "cancel that",
        "cancel this",
        "yes cancel",
        "yes cancel it",
        "please cancel",
        "please cancel it",
        "go ahead",
        "yes please",
    }


def is_cancel_question(message: str) -> bool:
    normalized = normalize_cancel_message(message)
    return normalized in {
        "cancel kar doon",
        "cancel kar dun",
        "order cancel kar doon",
        "order cancel kar dun",
        "should i cancel",
        "should i cancel my order",
        "should i cancel the order",
        "can i cancel",
        "can i cancel my order",
        "can i cancel the order",
    } or ("?" in message and is_cancel_cart(message))


def is_cart_only_cancel(message: str) -> bool:
    return "cart" in normalize_cancel_message(message).split()


def is_cancel_by_id(message: str) -> bool:
    return bool(
        re.fullmatch(
            r"(?:cancel(?: order)? ord_[a-z0-9]+|ord_[a-z0-9]+ cancel(?: kar (?:do|dein))?)",
            normalize_cancel_message(message),
        )
    ) and "?" not in message