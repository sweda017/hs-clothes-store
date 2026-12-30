"""Shared helpers: rate limiting, phone / email validation, code generation."""
import re
import secrets
import time

from django.conf import settings
from django.core.cache import cache


class RateLimited(Exception):
    pass


def check_rate_limit(session_id, limit=None, window=60):
    """Allow at most `limit` calls per `window` seconds for one chat session."""
    limit = limit or settings.CHAT_RATE_LIMIT_PER_MINUTE
    key = f"rl:{session_id}:{int(time.time() // window)}"
    count = cache.get(key, 0) + 1
    cache.set(key, count, timeout=window + 5)
    if count > limit:
        raise RateLimited("Too many messages. Please wait a moment and try again.")


def normalise_phone(value):
    """Return the 10 digit Indian mobile number, or '' when it is not valid."""
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else ""


def is_valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", (value or "").strip()))


def random_digits(n):
    return "".join(secrets.choice("0123456789") for _ in range(n))
