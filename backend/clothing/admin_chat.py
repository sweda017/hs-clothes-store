"""Owner chatbot: Gemini with tools when GEMINI_API_KEY is set, otherwise a built-in engine that understands
the same questions and commands (so the admin bot works offline too)."""
import logging
import re

from django.conf import settings

from core import gemini_client
from core.prompts import SYSTEM_PROMPTS
from core.utils import check_rate_limit

from .services.discounts import parse_discounts
from .services import exports
from .admin_tools import CATEGORY_LABEL, TOOL_DECLARATIONS, build_admin_impls
from .models import ChatMessage, Conversation
from .services import analytics as an

logger = logging.getLogger(__name__)
DEFAULT_QR = ["Show dashboard", "Today's sales", "Which products have low stock?", "Give me a complete business performance summary.", "What are the top 5 best-selling products?", "Browse all questions"]
HELP = ("I'm your admin assistant. Ask me any business question (sales, products, stock, customers, orders, profit, returns, offers, feedback) "
        "or tell me what to do, for example:\n`add product` · `set stock Black Casual Dress size M to 20` · `restock 10 Blue Denim Jeans size 32` · "
        "`update price of Grey Cotton T-Shirt to 649` · `mark order HS-8492 delivered` · `create coupon FESTIVE 15%`")
ADD_TEMPLATE = ("To add a product, send one line like:\n`add product name: Green Kurta, category: Women, type: Kurtas, price: 1199, cost: 600, colour: Green, sizes: S:5 M:10 L:8`")
STOP = set("the a an is are was were what which who how do does did we you i me my our of in on to for and or by with this that has have had been there give show all can should from it its be at as".split())


def _tokens(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("'s", "")):
        if w in STOP:
            continue
        w = w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
        out.add({"income": "sale", "turnover": "sale", "colours": "colour", "color": "colour", "doing": "performing", "performance": "performing", "going": "performing", "earning": "profit", "earnings": "profit"}.get(w, w))
    return out


_INDEX = [(cat, tid, _tokens(q)) for cat, topics in an.TOPICS.items() for tid, (_, q) in topics.items()]


# short everyday phrases that don't share enough words with the full questions
ALIASES = [(r"^(what is |what's |show |tell me )?(my |our |the |total )*profit\??$", ("profit", "total_profit")), (r"^(what is |show )?(my |our |the |total )*(revenue|sales|income)\??$", ("sales", "total_revenue")),
           (r"best customers|top customers|loyal customers|biggest customers", ("customer", "top10_customers")), (r"discounts? (given|amount|total)|total discounts?", ("marketing", "total_discount")),
           (r"coupons?|promo ?codes?", ("marketing", "top_coupon")), (r"ratings?\b|reviews?\b|stars?\b", ("feedback", "avg_rating")), (r"best sellers?|bestsellers?", ("product", "top5_products")),
           (r"what should i (sell|promote)", ("business", "promote")), (r"worst (selling )?products?", ("product", "lowest_product")), (r"dead stock|slow movers?|slow moving", ("inventory", "excess_inventory"))]


def match_topic(text):
    """Best matching (category, topic) for a free-text question, or None."""
    low = text.lower().strip()
    u = _tokens(text)
    best, score = None, 0
    for cat, tid, q in _INDEX:
        common = len(u & q)
        if not common or (common < 2 and len(q) > 2):
            continue
        s = 0.7 * common / len(q) + 0.3 * common / max(len(u), 1)
        if s > score:
            best, score = (cat, tid), s
    if score >= 0.5:
        return best
    return next((t for rx, t in ALIASES if re.search(rx, low)), None)


def _qr_after(cat, tid):
    ids = list(an.TOPICS[cat])
    nxt = [an.TOPICS[cat][ids[(ids.index(tid) + i) % len(ids)]][1] for i in range(1, 4)]
    return nxt + ["Show dashboard", "Browse all questions"]


def _kv(text):
    """'name: Green Kurta, category: Women, sizes: S:5 M:10' -> dict"""
    keys = "name|category|type|price|cost|colour|color|sizes|brand|badge|description"
    parts = re.split(rf"(?i)\b({keys})\s*[:=]\s*", text)
    d = {}
    for i in range(1, len(parts) - 1, 2):
        d[parts[i].lower()] = parts[i + 1].strip(" ,;")
    return d


def _num(s):
    return re.sub(r"[^\d.]", "", s or "")


def engine(conv, text, impls):
    """Offline owner assistant. Returns (reply, cards, quick_replies, tools_used)."""
    t = text.strip()
    low = t.lower()

    def call(tool, **kw):
        name = tool
        res = impls[tool](**kw)
        cards = res.pop("_cards", [])
        if not res.get("ok"):
            return res.get("error", "That didn't work."), [], None, [name]
        if res.get("needs_confirmation"):
            conv.state["admin_pending"] = {"tool": name, "args": kw}
            conv.save(update_fields=["state"])
            return res["message"] + " Reply **yes** to confirm.", [], ["Yes", "No"], [name]
        return (res.get("headline") or (cards[0]["headline"] if cards else "Done.")), cards, None, [name]

    pending = conv.state.get("admin_pending")
    if pending and low in ("yes", "y", "confirm", "ok", "yes confirm", "sure"):
        conv.state.pop("admin_pending")
        conv.save(update_fields=["state"])
        return call(pending["tool"], **pending["args"], confirmed=True)
    if pending:
        conv.state.pop("admin_pending")
        conv.save(update_fields=["state"])
        if low in ("no", "n", "cancel"):
            return "Okay, I won't do that.", [], DEFAULT_QR, []

    if low in ("hi", "hello", "hey", "help", "options", "what can you do", "what can you do?", "menu", "vanakkam"):
        return HELP, [], DEFAULT_QR, []
    if "browse all" in low or low in ("questions", "all questions", "list questions"):
        return "Pick a topic and I'll show every question I can answer:", [], [f"{v} questions" for v in CATEGORY_LABEL.values()], []
    m = re.fullmatch(r"(.+?) questions", low)
    if m:
        cat = next((c for c, lab in CATEGORY_LABEL.items() if lab.lower() == m.group(1)), None)
        if cat:
            return f"{CATEGORY_LABEL[cat]} questions I can answer. Tap one:", [], [q for _, q in an.TOPICS[cat].values()], []

    # ---- actions
    if re.match(r"(?i)(add|create|new)\s+(a\s+)?(new\s+)?product", t):
        d = _kv(t)
        need = [k for k in ("name", "category", "price", "sizes") if not d.get(k)]
        if need:
            return ADD_TEMPLATE, [], ["Show dashboard", "Browse all questions"], []
        return call("add_product", name=d["name"], category=d["category"], sub_category=d.get("type", ""), price=_num(d["price"]), cost_price=_num(d.get("cost", "0")) or 0,
                    colour=d.get("colour") or d.get("color", ""), sizes=d["sizes"], brand=d.get("brand") or "HS Originals", badge=d.get("badge", ""), description=d.get("description", ""))
    m = re.search(r"(?i)(?:set|change|update)\s+(?:the\s+)?stock\s+(?:of\s+|for\s+)?(.+?)\s+(?:in\s+)?size\s+(\w+)\s+(?:to|=)\s+(\d+)", t)
    if m:
        return call("set_stock", product=m.group(1), size=m.group(2), quantity=int(m.group(3)))
    m = (re.search(r"(?i)(?:add|restock|received)\s+(\d+)\s+(?:units?\s+|pcs\s+|pieces\s+)?(?:of\s+|to\s+|for\s+)?(.+?)\s+(?:in\s+)?size\s+(\w+)", t)
         or re.search(r"(?i)restock\s+(.+?)\s+size\s+(\w+)\s+(?:with\s+|by\s+)?(\d+)", t))
    if m:
        a = m.groups()
        n, prod, size = (a[0], a[1], a[2]) if a[0].isdigit() else (a[2], a[0], a[1])
        return call("add_stock", product=prod, size=size, units=int(n))
    m = re.search(r"(?i)(?:set|change|update)\s+(?:the\s+)?(price|cost(?:\s+price)?)\s+(?:of\s+|for\s+)?(.+?)\s+(?:to|=)\s+(?:₹|rs\.?\s*)?([\d,]+)", t)
    if m:
        return call("update_product", product=m.group(2), **{("price" if m.group(1).lower() == "price" else "cost_price"): _num(m.group(3))})
    m = re.search(r"(?i)\b(hide|unhide|show|delete|remove)\s+product\s+(.+)", t)
    if m:
        return call("update_product", product=m.group(2).strip(), active=m.group(1).lower() in ("show", "unhide"))
    m = re.search(r"(?i)\b(HS-\d{4,6})\b.*?\b(packed|shipped|delivered|cancel(?:led)?)\b|\b(pack|ship|deliver|cancel)\s+(?:order\s+)?(HS-\d{4,6})", t)
    if m:
        code = m.group(1) or m.group(4)
        word = (m.group(2) or m.group(3)).lower()
        status = {"pack": "packed", "ship": "shipped", "deliver": "delivered", "cancel": "cancelled", "cancelled": "cancelled"}.get(word, word)
        return call("update_order_status", reference_code=code, status=status)
    m = re.search(r"(?i)\b(RR-\d{3,6})\b.*?\b(approve|complete|reject)", t) or re.search(r"(?i)\b(approve|complete|reject)\w*\s+(?:return\s+)?(RR-\d{3,6})", t)
    if m:
        a = [x.lower() for x in m.groups()]
        code, verb = (a[0], a[1]) if a[0].startswith("rr") else (a[1], a[0])
        return call("update_return_status", reference_code=code.upper(), status={"approve": "approved", "complete": "completed", "reject": "rejected"}[verb])
    wanted = parse_discounts(t)
    if wanted:
        if any(p is None for _, p in wanted):
            return "What percentage? For example: give 20% discount on Women Kurtas.", [], DEFAULT_QR, []
        results = [call("set_category_discount", category=c, percent=p) for c, p in wanted]
        return (" ".join(r[0] for r in results), [x for r in results for x in r[1]], results[-1][2], [x for r in results for x in r[3]])
    m = re.search(r"(?i)(?:create|add|new)\s+(?:a\s+)?(?:coupon|discount|offer)\s+(?:code\s+)?([A-Za-z0-9]+)\s+(\d{1,2})\s*%?", t)
    if m:
        return call("create_discount", code=m.group(1), percent=int(m.group(2)))
    if re.search(r"(?i)dashboard|overview|stocks? and revenue", t):
        return call("show_dashboard")
    if re.search(r"(?i)\b(stock list|show (the )?stock|stock levels?)\b", t):
        return call("stock_list", status="all")

    # Specific-product questions must read the live catalogue, not a generic report.
    price_q = re.search(r"(?i)\b(?:price|cost|how much|selling price|rate)\b", t)
    if price_q:
        product_name = re.sub(
            r"(?i)^(?:please\s+)?(?:what(?:\'s| is)\s+)?(?:the\s+)?(?:price|cost|selling price|rate)\s+(?:of|for)\s+|^(?:how much is|how much does)\s+|\s+(?:price|cost)\??$",
            "", t
        ).strip(" ?!.,")
        product_name = re.sub(r"(?i)\b(?:please|tell me|can you tell me)\b", "", product_name).strip()
        if product_name and product_name.lower() not in {"it", "this", "that", "the product"}:
            reply, cards, _, used = call("get_product_details", product=product_name)
            return reply, cards, DEFAULT_QR, used
        return "Which product would you like the price for? Please tell me its name, for example **Navy Pleated Midi Skirt**.", [], DEFAULT_QR, []

    # Product price intelligence is read live from the product catalogue.
    if re.search(r"\b(expensive|highest priced|highest price|costliest)\b", low):
        from .services import catalogue
        from . import serializers as ser
        items = catalogue.search_products(in_stock_only=False, limit=5, sort_by="price_desc")
        if items:
            return f"{items[0].name} is currently the highest-priced active product at ₹{items[0].price:,.0f}.", [{"type": "products", "items": [ser.product_dict(p) for p in items]}], DEFAULT_QR, ["search_products"]
        return "There are no active products in the catalogue yet.", [], DEFAULT_QR, []
    if re.search(r"\b(cheapest|cheaper|lowest priced|lowest price|most affordable)\b", low):
        from .services import catalogue
        from . import serializers as ser
        items = catalogue.search_products(in_stock_only=False, limit=5, sort_by="price_asc")
        if items:
            return f"{items[0].name} is currently the lowest-priced active product at ₹{items[0].price:,.0f}.", [{"type": "products", "items": [ser.product_dict(p) for p in items]}], DEFAULT_QR, ["search_products"]
        return "There are no active products in the catalogue yet.", [], DEFAULT_QR, []
    if re.search(r"\b(selling more|selling most|sell the most|best selling|bestselling|top selling)\b", low):
        hit = ("product", "top5_products")
        reply, cards, _, used = call(f"{hit[0]}_report", topic=hit[1])
        return reply, cards, _qr_after(*hit), used

    hit = match_topic(t)
    if hit:
        reply, cards, _, used = call(f"{hit[0]}_report", topic=hit[1])
        return reply, cards, _qr_after(*hit), used

    # If the owner types only a product name (without saying "price"),
    # still resolve it and show its live catalogue details.
    product_result = impls["get_product_details"](product=t)
    if product_result.get("ok"):
        product_cards = product_result.pop("_cards", [])
        return product_result.get("headline", "Here are the product details."), product_cards, DEFAULT_QR, ["get_product_details"]

    return "I didn't catch that. " + HELP, [], DEFAULT_QR, []


def handle_admin_chat(session_id, text):
    text = (text or "").strip()
    if not text:
        raise ValueError("Please type a message.")
    if len(text) > 20000:
        raise ValueError("Messages including attached text must be at most 20,000 characters.")
    check_rate_limit(session_id)
    conv = Conversation.objects.filter(session_id=session_id).first() or Conversation.objects.create(session_id=session_id, state={"admin": True})
    if not conv.state.get("admin"):
        conv.state["admin"] = True
        conv.save(update_fields=["state"])
    um = ChatMessage.objects.create(conversation=conv, sender="user", message=text)
    impls = build_admin_impls(conv)
    reply, cards, qr, used, source = "", [], None, [], "rules"

    download = exports.chat_reply(conv, text)
    if download:
        reply, cards, qr = download
        source = "download"
    elif gemini_client.is_configured():
        try:
            hist = [("user" if m.sender == "user" else "model", m.message)
                    for m in reversed(list(conv.messages.exclude(id=um.id).order_by("-id")[: settings.CHAT_HISTORY_WINDOW]))]
            reply, cards, used = gemini_client.run_chat(SYSTEM_PROMPTS["admin"], hist, text, TOOL_DECLARATIONS, impls)
            source = "gemini"
            if not reply:
                raise RuntimeError("empty Gemini reply")
            qr = DEFAULT_QR
        except Exception:
            logger.exception("Gemini failed for admin chat - using built-in engine")
            reply, cards, used, source = "", [], [], "rules"
            conv.refresh_from_db()
    if source == "rules":
        reply, cards, qr, used = engine(conv, text, build_admin_impls(conv))
    qr = qr or DEFAULT_QR
    ChatMessage.objects.create(conversation=conv, sender="bot", message=reply, metadata={"cards": cards, "quick_replies": qr, "source": source})
    return {"reply": reply, "cards": cards, "quick_replies": qr, "source": source}


def admin_history(session_id, limit=50):
    conv = Conversation.objects.filter(session_id=session_id).first()
    if not conv or not conv.state.get("admin"):
        return []
    return [{"id": m.id, "sender": m.sender, "message": m.message, "cards": m.metadata.get("cards", []), "quick_replies": m.metadata.get("quick_replies", [])}
            for m in conv.messages.order_by("-id")[:limit][::-1]]
