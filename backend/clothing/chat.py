"""Chat orchestrator: Gemini (tool calling) with a rule-based fallback.

Every message is stored. Gemini errors / timeouts never reach the customer: we fall back to the
built-in engine, which uses the same database-backed tools.
"""
import logging
import re

from django.conf import settings

from core import gemini_client
from core.prompts import SYSTEM_PROMPTS
from core.utils import check_rate_limit

from . import engine
from .models import ChatMessage, Conversation
from .serializers import cart_dict
from .services.cart import get_cart
from .tools import TOOL_DECLARATIONS, build_tool_impls

logger = logging.getLogger(__name__)
CODE_PATTERN = re.compile(r"\b(?:HS|RR|HR)-\d{3,6}\b", re.I)
HANDOFF_TEXT = "Sorry, I couldn't complete that. Let me connect you to our team — tap **Staff** and we'll help you right away."


def get_conversation(session_id):
    conv = Conversation.objects.filter(session_id=session_id).first()
    return conv or Conversation.objects.create(session_id=session_id)


def _history(conv, exclude_id):
    msgs = conv.messages.exclude(id=exclude_id).order_by("-id")[: settings.CHAT_HISTORY_WINDOW]
    return [("user" if m.sender == "user" else "model", m.message) for m in reversed(list(msgs))]


def _guard(reply, tool_codes, user_text):
    """Block invented order/return/handoff codes: only codes returned by tools (or typed by the user) may appear."""
    allowed = {c.upper() for c in tool_codes} | {c.upper() for c in CODE_PATTERN.findall(user_text)}
    if any(c.upper() not in allowed for c in CODE_PATTERN.findall(reply)):
        logger.warning("Reply contained an unverified code; replaced")
        return None
    return reply


def _codes_from_cards(cards):
    codes = []
    for c in cards:
        if c["type"] == "order":
            codes.append(c["order"]["reference_code"])
        elif c["type"] == "return":
            codes.append(c["request"]["reference_code"])
        elif c["type"] == "handoff":
            codes.append(c["code"])
    return codes


def quick_replies_for(tools_used, cart_count):
    used = set(tools_used)
    if "place_order" in used:
        return ["Track my order", "Show popular picks"]
    if "add_to_cart" in used or "view_cart" in used:
        return ["Checkout", "Show popular picks", "Recommend my size"] if cart_count else engine.DEFAULT_QR
    if "search_products" in used or "get_product_details" in used:
        return engine.AFTER_SEARCH_QR
    if "recommend_size" in used:
        return ["View my bag", "Show popular picks"]
    if "get_order_status" in used or "create_return_request" in used:
        return ["Start a return", "Show popular picks"]
    return engine.DEFAULT_QR


def handle_chat(session_id, text):
    text = (text or "").strip()
    if not text:
        raise ValueError("Please type a message.")
    if len(text) > settings.CHAT_MAX_MESSAGE_LENGTH:
        raise ValueError(f"Messages can be at most {settings.CHAT_MAX_MESSAGE_LENGTH} characters.")
    check_rate_limit(session_id)

    conv = get_conversation(session_id)
    user_msg = ChatMessage.objects.create(conversation=conv, sender="user", message=text)
    impls = build_tool_impls(conv)
    reply, cards, qr, used, source = "", [], None, [], "rules"

    if gemini_client.is_configured():
        try:
            reply, cards, used = gemini_client.run_chat(
                SYSTEM_PROMPTS["clothing"], _history(conv, user_msg.id), text, TOOL_DECLARATIONS, impls)
            source = "gemini"
            if reply:
                reply = _guard(reply, _codes_from_cards(cards), text) or ""
            if not reply:
                raise RuntimeError("empty or unverified Gemini reply")
        except Exception:
            logger.exception("Gemini failed - using built-in engine")
            reply, cards, used, source = "", [], [], "rules"
            conv.refresh_from_db()

    if source == "rules":
        try:
            reply, cards, qr, used = engine.respond(conv, text, build_tool_impls(conv))
        except Exception:
            logger.exception("Fallback engine failed")
            reply, cards, qr, used = HANDOFF_TEXT, [], engine.DEFAULT_QR, []

    cart = cart_dict(get_cart(session_id))
    qr = qr or quick_replies_for(used, cart["count"])
    meta = {"cards": cards, "quick_replies": qr, "source": source}
    ChatMessage.objects.create(conversation=conv, sender="bot", message=reply, metadata=meta)
    return {"reply": reply, "cards": cards, "quick_replies": qr, "cart": cart, "source": source}


def history(session_id, limit=50):
    conv = Conversation.objects.filter(session_id=session_id).first()
    if not conv:
        return []
    out = []
    for m in conv.messages.order_by("-id")[:limit][::-1]:
        out.append({"id": m.id, "sender": m.sender, "message": m.message,
                    "cards": m.metadata.get("cards", []), "quick_replies": m.metadata.get("quick_replies", []),
                    "created_at": m.created_at.isoformat()})
    return out
