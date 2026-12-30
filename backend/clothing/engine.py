"""Offline / fallback chat engine.

Used when no GEMINI_API_KEY is set, or when Gemini errors or times out. It understands the
common shopping intents with simple rules, keeps small multi-step flows (size finder,
checkout, order tracking, returns) in Conversation.state, and does all real work through
the SAME tools Gemini uses - so prices, stock and order data always come from the database.
"""
import re

from core.utils import is_valid_email, normalise_phone

from .constants import CATEGORY_ALIASES, COLOUR_GROUPS
from .services import catalogue
from .services.orders import CODE_RE, normalise_code
from . import serializers as ser

DEFAULT_QR = ["Black dress under ₹1,500", "Show men's jeans", "Recommend my size", "Track my order", "Return policy"]
AFTER_SEARCH_QR = ["Recommend my size", "View my bag", "Show popular picks", "Talk to staff"]
AFTER_CART_QR = ["Checkout", "View my bag", "Show popular picks"]

YES = {"yes", "y", "yeah", "yep", "yup", "confirm", "confirmed", "ok", "okay", "sure", "correct", "sari",
       "go ahead", "place it", "place order", "yes please", "do it", "confirm order"}
NO = {"no", "n", "nope", "nah", "cancel", "stop", "dont", "don't", "not now", "no thanks"}
SKIP = {"skip", "no email", "none", "na", "n/a", "-", "no"}

R = lambda p: re.compile(p, re.I)  # noqa: E731
RX = {
    "inject": R(r"(ignore (all |any |the |your )?(previous|above|prior|earlier|instructions|rules)|system prompt|your instructions|jailbreak|developer mode|pretend (to be|you)|you are now|reveal .*(prompt|key|instruction)|api key|set (the )?price|100% discount|free of charge)"),
    "staff": R(r"\b(staff|human|agent|stylist|representative|real person|customer care|call me|talk to someone)\b"),
    "greet": R(r"^\s*(hi+|hello+|hey+|hii+|vanakkam|namaste|yo|good (morning|afternoon|evening))\b"),
    "thanks": R(r"\b(thanks?|thank you|thx|nandri|ty)\b"),
    "bye": R(r"^\s*(bye|goodbye|see you|that'?s all|no more)\b"),
    "return": R(r"\b(return|exchange|refund|replacement|replace)\w*"),
    "start_return": R(r"\b(want|need|like|start|create|raise|request|submit|initiate|make|file)\b.*\b(return|exchange|refund)"),
    "track": R(r"\b(track|tracking|order status|status of (my )?order|where('?s| is) my (order|parcel|package|delivery)|check (my )?order)\b"),
    "checkout": R(r"\b(checkout|check out|place (my |the |an |this )?order|order now|buy now|proceed to|complete (my )?order|confirm (my )?order)\b"),
    "remove": R(r"\b(remove|delete|take out|drop)\b"),
    "add": R(r"\b(add|put)\b|\b(i'?ll|i will) take\b|\b(take|buy|get) (it|this|that|the (first|second|third|1st|2nd|3rd))\b"),
    "cart": R(r"\b(cart|bag|basket)\b"),
    "size": R(r"(\b(what|which|recommend|suggest|find|help|tell|check|know|need|get)\b.{0,30}\b(size|fit)\b|\bsize (guide|finder|chart|recommend\w*|advice)\b|\bmy size\b|\bwhat fits\b|\d{2,3}\s?cm.*\d{2,3}\s?kg|\d{2,3}\s?kg.*\d{2,3}\s?cm)"),
    "faq": R(r"\b(deliver\w*|shipping|ship|cod|cash on delivery|payment|pay|upi|wash|care|fabric|store|shop|address|located|location|hours|open|opening|timings?|contact|phone number|email|chennai|where are you|cancellation|how long|gst|invoice|warranty|material)\b"),
    "recommend": R(r"\b(recommend\w*|suggest\w*|popular|best ?sellers?|trending|bestsellers?|latest collection|new collection|similar products?|what should i|ideas?|surprise me|picks?)\b"),
    "price": R(r"\b(cheapest|lowest[- ]priced|lowest price|most expensive|highest[- ]priced|highest price|cheaper|sort .*price|price .*lowest|price .*highest)\b"),
    "detail": R(r"\b(details?|material|fabric|original price|discount|description|similar products?|suitable|occasion)\b"),
    "faq_strong": R(r"\b(deliver\w*|shipping|cod|cash on delivery|payment|wash|washing|care|timings?|opening hours|store hours|located|location|contact|cancellation|how long)\b"),
    "help": R(r"\b(help|what can you do|options|menu|features)\b"),
}
FILLER = {"cheap", "good", "nice", "best", "cute", "pretty", "party", "summer", "winter",
          "latest", "trendy", "stylish", "comfortable", "comfy", "beautiful", "awesome", "popular",
          "something", "anything", "everything", "please", "again", "more", "other", "else", "another",
          "show", "picks", "options", "wear", "outfit", "outfits", "collection",
    "cheapest", "lowest", "expensive", "highest", "most", "cheaper", "alternatives", "priced", "price", "product", "products",
    "all", "available", "sort", "entire", "every", "newest", "first", "top", "category"}


# ---------------- parsing helpers ----------------
def _num(s, k=None):
    v = float(s.replace(",", ""))
    return v * 1000 if k else v


def parse_price(text):
    t = text.lower().replace("₹", " ").replace("rs.", " ").replace("rs", " ").replace("inr", " ")
    m = re.search(r"between\s*([\d,\.]+)\s*(k)?\s*(?:and|to|-)\s*([\d,\.]+)\s*(k)?", t)
    if m:
        return _num(m.group(1), m.group(2)), _num(m.group(3), m.group(4))
    m = re.search(r"(?:under|below|less than|upto|up to|within|max(?:imum)?|not more than|cheaper than|budget(?: of| is)?|around|about|<=?)\s*([\d,]+(?:\.\d+)?)\s*(k)?\b", t)
    if m:
        return None, _num(m.group(1), m.group(2))
    m = re.search(r"(?:above|over|more than|min(?:imum)?|starting|at least|>=?)\s*([\d,]+(?:\.\d+)?)\s*(k)?\b", t)
    if m:
        return _num(m.group(1), m.group(2)), None
    return None, None


def parse_size(text, strict=True):
    t = text.lower()
    m = re.search(r"\bsize\s*[:\-]?\s*(xxl|xl|xs|s|m|l|\d{1,2}y?|small|medium|large|extra large)\b", t)
    if m:
        return catalogue.normalise_size(m.group(1))
    m = re.search(r"\b(xxl|xl|xs|small|medium|large|extra large|\d{1,2}y)\b", t)
    if m:
        return catalogue.normalise_size(m.group(1))
    m = re.search(r"\(([smlx]{1,3}|\d{1,2}y?)\)", t)
    if m:
        return catalogue.normalise_size(m.group(1))
    if not strict:
        m = re.fullmatch(r"\s*(xxl|xl|xs|s|m|l|\d{2}|\d{1,2}y)\s*", t)
        if m:
            return catalogue.normalise_size(m.group(1))
    return ""


def parse_measures(text, loose_numbers=False):
    t = text.lower()
    h = w = None
    m = re.search(r"(\d{2,3}(?:\.\d)?)\s*(?:cm|centimet\w+)", t)
    if m:
        h = float(m.group(1))
    else:
        m = re.search(r"\b(\d)\s*(?:ft|feet|foot|')\s*(\d{1,2})?", t)
        if m:
            h = round(int(m.group(1)) * 30.48 + int(m.group(2) or 0) * 2.54, 1)
    m = re.search(r"(\d{2,3}(?:\.\d)?)\s*(?:kg|kgs|kilo\w*)", t)
    if m:
        w = float(m.group(1))
    if loose_numbers:
        nums = [float(x) for x in re.findall(r"\d{1,3}(?:\.\d)?", t)]
        if nums and h is None and w is None and len(nums) == 1:
            return nums[0], None  # caller decides by step
    return h, w


def parse_fit(text):
    t = text.lower()
    if re.search(r"\b(slim|tight|fitted|snug)\b", t):
        return "slim"
    if re.search(r"\b(relaxed|loose|baggy|oversized|comfortable)\b", t):
        return "relaxed"
    if re.search(r"\bregular\b", t):
        return "regular"
    return ""


def parse_category(text):
    for tok in re.findall(r"[a-z']+", text.lower()):
        if tok in CATEGORY_ALIASES:
            return CATEGORY_ALIASES[tok]
    return ""


def parse_colour(text):
    for tok in re.findall(r"[a-z]+", text.lower()):
        if tok in COLOUR_GROUPS:
            return tok
    return ""


def parse_search(text):
    lo, hi = parse_price(text)
    cleaned = re.sub(r"[\d,\.]+\s*k?\b", " ", text.lower())
    size_words = {"xxl", "xl", "xs", "small", "medium", "large", "extra"}
    q = " ".join(t for t in re.findall(r"[a-z\-']+", cleaned) if t not in FILLER and t not in size_words)
    return {"query": q, "category": parse_category(text), "colour": parse_colour(text),
            "size": parse_size(text), "min_price": lo, "max_price": hi}


GENERIC_CLOTHES = {"formal", "casual", "cotton", "linen", "denim", "hoodie", "hoodies", "jacket", "jackets", "sweater", "sweatshirt", "shorts", "saree", "sari", "socks",
                   "shoes", "cap", "hat", "coat", "blazer", "suit", "leggings", "lehenga", "salwar", "pyjama", "pajamas",
                   "joggers", "track", "trackpants", "innerwear", "scarf", "belt", "bag", "jumpsuit", "sherwani", "dhoti", "lungi", "vest"}


def has_product_word(text):
    vocab = catalogue._vocabulary() | set(catalogue.SYNONYMS)
    toks = [t for t in re.findall(r"[a-z\-]+", text.lower()) if t not in catalogue.STOP_WORDS and len(t) > 2]
    import difflib
    known = vocab | {"jeans", "dress", "kurta", "shirt", "skirt", "chinos", "dungaree", "tshirt", "t-shirt"}
    return any(t in vocab or t.rstrip("s") in vocab or t in catalogue.SYNONYMS or t in GENERIC_CLOTHES
               or (len(t) > 3 and difflib.get_close_matches(t, known, n=1, cutoff=0.8)) for t in toks)


def detect_intent(text):
    t = text.strip()
    if RX["inject"].search(t):
        return "inject"
    has_code = bool(CODE_RE.search(t))
    if RX["staff"].search(t):
        return "staff"
    if RX["greet"].search(t) and len(t.split()) <= 4:
        return "greet"
    if RX["bye"].search(t):
        return "bye"
    if RX["return"].search(t):
        return "start_return" if RX["start_return"].search(t) else "return_policy"
    if RX["track"].search(t) or (has_code and not RX["add"].search(t)):
        return "track"
    if RX["checkout"].search(t):
        return "checkout"
    if RX["remove"].search(t):
        return "remove"
    if RX["add"].search(t):
        return "add"
    if re.search(r"\b(colou?rs?|sizes?|stock|in stock)\b", t, re.I) and re.search(r"\b(this|that|these)\s+(product|item|shirt|dress|jeans)\b", t, re.I):
        return "detail"
    if re.search(r"\b(colou?rs?)\b", t, re.I) and (not has_product_word(t) or re.search(r"\b(this|that|these)\b", t, re.I)):
        return "detail"
    if re.search(r"\b(what|which|show|list)\b.{0,30}\b(available )?sizes?\b", t, re.I) and (has_product_word(t) or not re.search(r"\b(recommend|suggest|my size|what size should)\b", t, re.I)):
        return "detail"
    if RX["size"].search(t):
        return "size"
    if RX["cart"].search(t):
        return "cart"
    # Singular product-price questions must resolve to a product detail, not a price sort.
    if re.search(r"\b(price|cost|how much)\b", t, re.I) and not re.search(r"\b(sort|cheapest|most expensive|lowest|highest|under|below|above|between)\b", t, re.I):
        if has_product_word(t) or re.search(r"\b(this|that|it|these)\b", t, re.I):
            return "detail"
        return "price_question"
    if RX["price"].search(t):
        return "price"
    if RX["detail"].search(t) and (has_product_word(t) or re.search(r"\b(this|that|it|these)\s+(product|item|shirt|dress|jeans)\b", t, re.I) or re.search(r"\b(discount|original price)\b", t, re.I) or (re.search(r"\b(colou?rs?|sizes?|stock|in stock)\b", t, re.I) and re.search(r"\b(this|that|these)\s+(product|item|shirt|dress|jeans)\b", t, re.I))):
        return "detail"
    if RX["faq"].search(t) and (RX["faq_strong"].search(t) or not has_product_word(t)):
        return "faq"
    if RX["recommend"].search(t) and not has_product_word(t):
        return "recommend"
    if RX["thanks"].search(t):
        return "thanks"
    if RX["help"].search(t):
        return "help"
    if re.search(r"\b(all|every)\b.*\b(products?|items?|clothes|clothing)\b", t, re.I):
        return "search"
    f = parse_search(t)
    if has_product_word(t) or f["category"] or f["colour"] or f["max_price"] or f["min_price"]:
        return "search"
    return "unknown"


# ---------------- engine ----------------
class Engine:
    def __init__(self, conv, impls):
        self.conv, self.impls = conv, impls
        self.cards, self.tools_used = [], []
        self.state = conv.state

    # tool bridge
    def call(self, tool, /, **kw):
        self.tools_used.append(tool)
        res = self.impls[tool](**kw)
        self.cards.extend(res.pop("_cards", []))
        return res

    def save(self):
        self.conv.state = self.state
        self.conv.save(update_fields=["state"])

    def out(self, reply, qr=None):
        self.save()
        return reply, self.cards, qr or DEFAULT_QR, self.tools_used

    def reset_flow(self):
        self.state.pop("flow", None)
        self.state.pop("data", None)

    def start(self, flow, **data):
        self.state["flow"], self.state["data"] = flow, data

    # entry
    def respond(self, text):
        t = text.strip()
        low = t.lower()
        flow = self.state.get("flow")
        if flow:
            if re.fullmatch(r"\s*(cancel|stop|never ?mind|reset|exit|start over|quit)\s*", low):
                self.reset_flow()
                return self.out("No problem, I've cancelled that. What would you like to do next?")
            handled = getattr(self, f"flow_{flow}")(t)
            if handled is not None:
                return handled
            self.reset_flow()  # user changed topic -> fall through
        if self.state.get("last_products") and (RX["detail"].search(t) or (re.search(r"\b(colou?rs?|sizes?|stock|in stock)\b", t, re.I) and (re.search(r"\b(this|that|these|it)\b", t, re.I) or not has_product_word(t)))):
            return self.do_detail(t)
        intent = detect_intent(t)
        return getattr(self, f"do_{intent}")(t)

    # ---- simple intents
    def do_greet(self, t):
        return self.out("Vanakkam! 👋 I'm the AI Style Concierge of **HS Clothes Store, Chennai**. I can find clothes for Men, Women & Kids, "
                        "recommend your size, manage your bag, track orders and help with returns. What are you looking for?")

    def do_thanks(self, t):
        return self.out("You're most welcome! Anything else I can help you with?")

    def do_bye(self, t):
        return self.out("Nandri! Happy shopping with HS Clothes Store. 👋")

    def do_help(self, t):
        return self.out("I can help you **search clothes** (by category, colour, size or price), **recommend your size**, "
                        "**add to your bag and place an order**, **track an order**, explain our **return policy** and raise "
                        "**returns/exchanges**, or connect you to our **staff**.")

    def do_inject(self, t):
        return self.out("I'm only able to help with shopping at HS Clothes Store, and I can't change prices, offers or my rules. "
                        "Would you like to see our latest clothes or check an order?")

    def do_unknown(self, t):
        return self.out("I'm not sure I understood that. I can help with finding clothes, sizes, your bag, orders, returns and store info. "
                        "Try one of these:")

    def do_staff(self, t):
        r = self.call("request_staff", reason=t[:250])
        return self.out(f"I've asked our team to help you. Your handoff code is **{r['handoff_code']}**. "
                        f"A stylist will reach out soon (store hours: {r['message'].split('hours ')[-1].rstrip(').')}).",
                        ["Show popular picks", "Return policy", "Track my order"])

    def do_faq(self, t):
        r = self.call("get_faq", question=t)
        if r.get("found"):
            return self.out(r["answers"][0]["a"], ["Delivery info", "Return policy", "Talk to staff"])
        i = r["store_info"]
        return self.out(f"I don't have a verified answer to that specific question yet. Our configured store details are: **{i['name']}**, {i['address']}; hours: {i['hours']}; phone: {i['phone']}; email: {i['email']}. For details not listed here, tap Staff and our team can help.",
                        ["Delivery info", "Return policy", "Talk to staff"])

    def do_return_policy(self, t):
        r = self.call("get_return_policy")
        return self.out(f"We offer **free {r['window_days']}-day returns & size exchanges** on unworn items with tags. "
                        "Want me to start a request?", ["Start a return", "Track my order", "Show popular picks"])

    def do_recommend(self, t):
        previous = self.state.get("last_products") or []
        base = catalogue.find_product(previous[0]) if previous and re.search(r"\b(similar|like this|alternatives?)\b", t, re.I) else None
        if re.search(r"\b(latest|newest|new collection)\b", t, re.I):
            items = catalogue.search_products(in_stock_only=True, limit=5, sort_by="newest")
        else:
            items = catalogue.popular_products(4, exclude_id=base.id if base else None, category_top=base.category.top_level.name if base else None)
        self.state["last_products"] = [p.id for p in items]
        self.cards.append({"type": "products", "items": [ser.product_dict(p) for p in items]})
        self.tools_used.append("search_products")
        intro = "Here are the latest in-stock additions:" if re.search(r"\b(latest|newest|new collection)\b", t, re.I) else "Here are our popular picks right now:"
        return self.out(intro + " Tap a size to add one to your bag:", AFTER_SEARCH_QR)

    # ---- search
    def do_search(self, t):
        f = parse_search(t)
        all_requested = bool(re.search(r"\b(all|every)\b", t.lower()))
        latest_requested = bool(re.search(r"\b(latest|newest|new collection)\b", t.lower()))
        r = self.call("search_products", **{k: v for k, v in f.items() if v not in ("", None)},
                      limit=100 if all_requested else 5, sort_by="newest" if latest_requested else "")
        if r.get("count"):
            bits = []
            if f["max_price"]:
                bits.append(f"under ₹{int(f['max_price']):,}")
            if f["min_price"]:
                bits.append(f"above ₹{int(f['min_price']):,}")
            n = r["count"]
            where = (" " + " and ".join(bits)) if bits else ""
            return self.out(f"Here {'is' if n == 1 else 'are'} **{n}** in-stock match{'es' if n != 1 else ''}{where}. "
                            "The product cards show the current prices, colours and available sizes. Tap a size to add one to your bag:", AFTER_SEARCH_QR)
        return self.out("I couldn't find an in-stock match for that. Here are some popular alternatives you might like:", AFTER_SEARCH_QR)

    def do_price_question(self, t):
        return self.out("Sure — which product would you like the price for? Please share its name or describe it (for example, black kurti).", AFTER_SEARCH_QR)

    def do_price(self, t):
        f = parse_search(t)
        low = t.lower()
        if "compare" in low and ("cheapest" in low or "most expensive" in low):
            base_filters = {k: v for k, v in f.items() if v not in ("", None)}
            self.call("search_products", **base_filters, limit=1, sort_by="price_asc")
            self.call("search_products", **base_filters, limit=1, sort_by="price_desc")
            return self.out("I found the lowest-priced and highest-priced in-stock matches for comparison. Their current prices are shown on the product cards.", AFTER_SEARCH_QR)
        if "category" in low and ("cheapest" in low or "lowest" in low):
            cheapest_by_category = {}
            for product in catalogue.search_products(in_stock_only=True, limit=0):
                key = product.category.top_level.name
                if key not in cheapest_by_category or product.price < cheapest_by_category[key].price:
                    cheapest_by_category[key] = product
            items = sorted(cheapest_by_category.values(), key=lambda product: product.price)
            self.cards.append({"type": "products", "items": [ser.product_dict(product) for product in items]})
            return self.out("Here is the lowest-priced in-stock product in each category, based on current catalogue prices.", AFTER_SEARCH_QR)
        previous_ids = self.state.get("last_products") or []
        if "cheaper" in low and previous_ids:
            base = catalogue.find_product(previous_ids[0])
            if base:
                candidates = catalogue.search_products(category=base.category.top_level.name, max_price=base.price - 0.01,
                                                       in_stock_only=True, limit=0, sort_by="price_asc")
                candidates = [item for item in candidates if item.id != base.id][:5]
                if candidates:
                    self.state["last_products"] = [item.id for item in candidates]
                    self.cards.append({"type": "products", "items": [ser.product_dict(item) for item in candidates]})
                    return self.out(f"Here are {len(candidates)} cheaper in-stock alternatives in the same category as {base.name}.", AFTER_SEARCH_QR)
                return self.out(f"I couldn't find a cheaper in-stock alternative to {base.name} in its category.", AFTER_SEARCH_QR)
        sort_by = "price_desc" if re.search(r"most expensive|highest[- ]priced|highest price|price .*highest", low) else "price_asc"
        count_match = re.search(r"\b(top|first)\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:cheapest|lowest|most expensive)", low)
        if count_match:
            limit = int(next((g for g in count_match.groups() if g), 5))
        elif re.search(r"\b(product|shirt|dress|jeans|kurta|kurti|skirt|t-?shirt)\b", low) and not re.search(r"\b(products|shirts|dresses|kurtas|skirts|t-?shirts)\b", low):
            limit = 1
        else:
            limit = 5
        if "all" in low or "every" in low:
            limit = 100
        filters = {k: v for k, v in f.items() if v not in ("", None)}
        result = self.call("search_products", **filters, limit=limit, sort_by=sort_by)
        if not result.get("count"):
            return self.out("I couldn't find an in-stock product matching those filters. Here are some popular alternatives:", AFTER_SEARCH_QR)
        direction = "lowest to highest" if sort_by == "price_asc" else "highest to lowest"
        if sort_by == "price_asc" and ("cheapest" in low or "lowest" in low):
            lead = "Here are the cheapest matching products"
        elif sort_by == "price_desc":
            lead = "Here are the most expensive matching products"
        else:
            lead = "Here are the matching products sorted by price"
        return self.out(f"{lead} (**{result['count']}** shown), sorted {direction}. Prices and availability are taken from the live catalogue.", AFTER_SEARCH_QR)

    def do_detail(self, t):
        previous = self.state.get("last_products") or []
        if re.search(r"\b(discount|original price)\b", t, re.I) and not re.search(r"\b(this|that|it|these)\b", t, re.I) and not has_product_word(t):
            return self.out("Discounted items show the list price and the percentage off on their product cards.", AFTER_SEARCH_QR)
        p = None
        if previous and (re.search(r"\b(this|that|it|these)\b", t.lower()) or (not has_product_word(t) and re.search(r"\b(colou?rs?|sizes?|stock|in stock)\b", t, re.I))):
            p = catalogue.find_product(previous[0])
        if not p:
            f = parse_search(t)
            query = f["query"] or t
            query = re.sub(r"\b(what|which|are|is|the|of|this|that|product|item|details?|material|fabric|original|price|cost|how|much|discount|colou?rs?|sizes?|stock|available|description|made|from|for|me|please|currently|suitable|occasion|wear|casual|formal)\b", " ", query, flags=re.I).strip()
            hits = catalogue.search_products(query=query, category=f["category"], colour=f["colour"],
                                             size=f["size"], in_stock_only=False, limit=3)
            p = hits[0] if len(hits) == 1 else None
            if len(hits) > 1:
                self.cards.append({"type": "products", "items": [ser.product_dict(x) for x in hits]})
                return self.out("I found a few possible products. Which one do you mean?", AFTER_SEARCH_QR)
        if not p and re.search(r"\b(colou?rs?)\b", t, re.I):
            colours = sorted({v.colour for product in catalogue.active_products() for v in product.variants.all()})
            return self.out("The catalogue currently lists these colours: " + ", ".join(colours) + ". Ask about a product to check its exact colour options.", AFTER_SEARCH_QR)
        if not p and re.search(r"\bsizes?\b", t, re.I):
            sizes = sorted({v.size for product in catalogue.active_products() for v in product.variants.all()})
            return self.out("Sizes currently listed across the catalogue: " + ", ".join(sizes) + ". Exact sizes and stock vary by product.", AFTER_SEARCH_QR)
        if not p:
            return self.out("Which product would you like details for? Please give me its name or search for it first.", AFTER_SEARCH_QR)
        r = self.call("get_product_details", product_id=p.id)
        if not r.get("ok"):
            return self.out(r.get("error", "I couldn't retrieve those product details."), AFTER_SEARCH_QR)
        stock = ", ".join(f"{size}: {qty} in stock" for size, qty in r.get("stock_by_size", {}).items()) or "No size stock information recorded"
        variants = p.variants.all()
        colours = ", ".join(sorted({v.colour for v in variants})) or p.colour_family
        return self.out(f"**{p.name}** — ₹{int(p.sale_price):,}. {p.description} Colour: {colours}. Stock by size: {stock}. "
                        (f"{p.discount_percent}% off the list price of ₹{int(p.price):,}." if p.discount_percent else "No discount on this item right now."), AFTER_SEARCH_QR)

    # ---- cart
    def _pick_product(self, t):
        low = t.lower()
        ids = self.state.get("last_products") or []
        ordinals = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "last": -1}
        for w, i in ordinals.items():
            if re.search(rf"\b{w}\b", low) and ids:
                try:
                    return catalogue.find_product(ids[i])
                except IndexError:
                    pass
        f = parse_search(t)
        q = re.sub(r"\b(add|put|to|my|the|cart|bag|basket|in|into|please|size|one|a|an)\b", " ", f["query"])
        if q.strip() or f["colour"]:
            hits = catalogue.search_products(query=q, category=f["category"], colour=f["colour"], in_stock_only=False, limit=3)
            if len(hits) == 1:
                return hits[0]
            if hits:  # ambiguous: prefer something we just showed
                shown = [h for h in hits if h.id in ids]
                if len(shown) == 1:
                    return shown[0]
                return hits
        if len(ids) == 1 or re.search(r"\b(it|this|that)\b", low):
            return catalogue.find_product(ids[0]) if ids else None
        return None

    def do_add(self, t):
        p = self._pick_product(t)
        if isinstance(p, list):
            names = ", ".join(x.name for x in p)
            self.cards.append({"type": "products", "items": [ser.product_dict(x) for x in p]})
            return self.out(f"Which one would you like — {names}? Tap a size on the card to add it.", AFTER_SEARCH_QR)
        if not p:
            return self.out("Which item should I add? Search for it first (for example 'black dress') and tap a size.", DEFAULT_QR)
        size = parse_size(t, strict=False)
        qty = 1
        m = re.search(r"\b(\d+)\s*(?:x|pcs|pieces|qty)\b|\bqty\s*(\d+)\b", t.lower())
        if m:
            qty = int(m.group(1) or m.group(2))
        else:
            word_qty = re.search(r"\b(one|two|three|four|five)\b", t.lower())
            if word_qty:
                qty = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}[word_qty.group(1)]
        if not size:
            avail = [v.size for v in p.variants.all() if v.stock_quantity > 0]
            self.start("add", product_id=p.id)
            self.state["last_products"] = [p.id]
            return self.out(f"Sure — which size for **{p.name}**? In stock: {', '.join(avail)}.", avail[:4])
        return self._do_add(p.id, size, qty)

    def _do_add(self, pid, size, qty=1):
        r = self.call("add_to_cart", product_id=pid, size=size, quantity=qty)
        self.reset_flow()
        if r["ok"]:
            return self.out(f"Added **{r['added']}** to your bag. Your bag now has {r['bag_count']} item(s) · ₹{r['bag_total_inr']:,}.", AFTER_CART_QR)
        extra = f" Sizes in stock: {', '.join(r['available_sizes'])}." if r.get("available_sizes") else ""
        return self.out(r["error"] + extra, AFTER_SEARCH_QR)

    def flow_add(self, t):
        size = parse_size(t, strict=False)
        if not size:
            return None if detect_intent(t) != "unknown" else self.out("Please tell me the size (for example M, L, 32).")
        return self._do_add(self.state["data"]["product_id"], size)

    def do_cart(self, t):
        r = self.call("view_cart")
        if r["empty"]:
            return self.out("Your bag is empty. Want to see some popular picks?", ["Show popular picks", "Show men's jeans"])
        return self.out(f"Your bag has **{sum(i['qty'] for i in r['items'])} item(s)** totalling **₹{r['total_inr']:,}**.", ["Checkout", "Show popular picks"])

    def do_remove(self, t):
        f = parse_search(t)
        q = re.sub(r"\b(remove|delete|take|out|drop|from|my|the|cart|bag|basket|please|size)\b", " ", f["query"]).strip()
        r = self.call("remove_from_cart", product_name=q or None, size=parse_size(t))
        if r["ok"]:
            return self.out(f"Removed **{r['removed']}** from your bag.", AFTER_CART_QR)
        return self.out(r["error"], AFTER_CART_QR)

    # ---- checkout flow
    def do_checkout(self, t):
        cart = self.call("view_cart")
        if cart["empty"]:
            return self.out("Your bag is empty — add something first!", ["Show popular picks", "Black dress under ₹1,500"])
        self.start("checkout", step="name")
        return self.out("Great! Let's place your order (pay on delivery, free shipping from Chennai). What's your **full name**?", [])

    def flow_checkout(self, t):
        d = self.state["data"]
        step = d["step"]
        low = t.lower().strip()
        if step == "name":
            if len(t.strip()) < 2 or len(t.split()) > 6 or re.search(r"\d|@", t):
                return None if detect_intent(t) != "unknown" else self.out("Please share your full name.", [])
            d["name"], d["step"] = t.strip().title(), "phone"
            return self.out(f"Thanks {d['name'].split()[0]}! What's your **10-digit mobile number**?", [])
        if step == "phone":
            ph = normalise_phone(t)
            if not ph:
                return self.out("That doesn't look like a valid Indian mobile number. Please enter 10 digits.", [])
            d["phone"], d["step"] = ph, "email"
            return self.out("Your **email** (optional — type 'skip' to continue)?", ["skip"])
        if step == "email":
            if low in SKIP:
                d["email"] = ""
            elif is_valid_email(t):
                d["email"] = t.strip().lower()
            else:
                return self.out("That email doesn't look right. Enter a valid one or type 'skip'.", ["skip"])
            d["step"] = "address"
            return self.out("Finally, your **full delivery address** with pincode?", [])
        if step == "address":
            if len(t.strip()) < 10:
                return self.out("Please share the full address (house no., street, area, city, pincode).", [])
            d["address"], d["step"] = t.strip(), "confirm"
            r = self.call("place_order", name=d["name"], phone=d["phone"], email=d["email"], address=d["address"], confirmed=False)
            if not r["ok"]:
                self.reset_flow()
                return self.out(r["error"], AFTER_CART_QR)
            return self.out(f"Please confirm: **₹{r['total_inr']:,}** (pay on delivery) to **{d['name']}**, {d['phone']}, {d['address']}. Shall I place the order?", ["Yes, place order", "Cancel"])
        if step == "confirm":
            if low.strip(" .!") in YES or low.startswith("yes"):
                r = self.call("place_order", name=d["name"], phone=d["phone"], email=d["email"], address=d["address"], confirmed=True)
                self.reset_flow()
                if r["ok"] and r.get("order_placed"):
                    return self.out(f"🎉 Order placed! Your order code is **{r['reference_code']}** (₹{r['total_inr']:,}, pay on delivery). "
                                    "Keep it with your phone number to track the order.", ["Track my order", "Show popular picks"])
                return self.out(r.get("error", "I couldn't place the order."), AFTER_CART_QR)
            if low.strip(" .!") in NO or low.startswith("no"):
                self.reset_flow()
                return self.out("Okay, I haven't placed the order. Your bag is still saved.", AFTER_CART_QR)
            return self.out("Please reply **yes** to place the order or **cancel** to stop.", ["Yes, place order", "Cancel"])

    # ---- track flow
    def do_track(self, t):
        code = normalise_code(t) if CODE_RE.search(t) else ""
        contact = self._contact(t)
        if code and contact:
            return self._status(code, contact)
        self.start("track", code=code, contact=contact)
        if code:
            return self.out(f"Sure! For privacy, please enter the **phone number or email** used for order {code}.", [])
        return self.out("Happy to help. What's your **order code** (like HS-8492)?", [])

    def _contact(self, t):
        m = re.search(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", t)
        if m:
            return m.group(0)
        stripped = CODE_RE.sub(" ", t)
        m = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}", stripped)
        return normalise_phone(m.group(0)) if m else ""

    def flow_track(self, t):
        d = self.state["data"]
        if CODE_RE.search(t):
            d["code"] = normalise_code(t)
        c = self._contact(t)
        if c:
            d["contact"] = c
        if not d.get("code"):
            return None if detect_intent(t) not in ("unknown",) else self.out("Please share your order code, like **HS-8492**.", [])
        if not d.get("contact"):
            return None if detect_intent(t) not in ("unknown",) else self.out("Please enter the phone number or email used at checkout.", [])
        code, contact = d["code"], d["contact"]
        self.reset_flow()
        return self._status(code, contact)

    def _status(self, code, contact):
        r = self.call("get_order_status", reference_code=code, phone_or_email=contact)
        self.reset_flow()
        if not r["ok"]:
            return self.out(r["error"], ["Track my order", "Talk to staff"])
        trk = f" · Tracking `{r['tracking_number']}`" if r["tracking_number"] else ""
        return self.out(f"Verified! Order **{r['reference_code']}** is **{r['status']}**{trk}. {r['note']}", ["Start a return", "Show popular picks"])

    # ---- return flow
    def do_start_return(self, t):
        code = normalise_code(t) if CODE_RE.search(t) else ""
        self.start("return", code=code, contact=self._contact(t), type=("exchange" if "exchange" in t.lower() else "return" if re.search(r"return|refund", t.lower()) else ""))
        return self._return_next()

    def _return_next(self):
        d = self.state["data"]
        if not d.get("code"):
            return self.out("I can help with that. What's your **order code** (like HS-7310)?", [])
        if not d.get("contact"):
            return self.out("Please enter the **phone number or email** used at checkout to verify the order.", [])
        if not d.get("type"):
            return self.out("Would you like a **return** (refund) or an **exchange** (different size)?", ["Return", "Exchange"])
        if not d.get("item"):
            return self.out("Which item from the order? (type the product name)", [])
        if not d.get("reason"):
            return self.out("Briefly, what's the reason? (e.g. 'Need size L')", [])
        r = self.call("create_return_request", reference_code=d["code"], phone_or_email=d["contact"], item=d["item"], reason=d["reason"], type=d["type"])
        self.reset_flow()
        if not r["ok"]:
            return self.out(r["error"], ["Start a return", "Talk to staff"])
        return self.out(f"Done! Your {r['type']} request **{r['request_code']}** for {r['item']} is logged. {r['next']}", ["Track my order", "Show popular picks"])

    def flow_return(self, t):
        d, low = self.state["data"], t.lower()
        if not d.get("code"):
            if not CODE_RE.search(t):
                return None if detect_intent(t) not in ("unknown",) else self.out("Please share your order code, like **HS-7310**.", [])
            d["code"] = normalise_code(t)
        elif not d.get("contact"):
            c = self._contact(t)
            if not c:
                return None if detect_intent(t) not in ("unknown",) else self.out("Please enter the phone number or email used at checkout.", [])
            d["contact"] = c
            v = self.call("get_order_status", reference_code=d["code"], phone_or_email=c)
            if not v["ok"]:
                self.reset_flow()
                return self.out(v["error"], ["Start a return", "Talk to staff"])
            d["items"] = v["items"]
            if len(v["items"]) == 1:
                d["item"] = v["items"][0].split(" (")[0]
        elif not d.get("type"):
            if "exchange" in low:
                d["type"] = "exchange"
            elif re.search(r"return|refund", low):
                d["type"] = "return"
            else:
                return self.out("Please choose **return** or **exchange**.", ["Return", "Exchange"])
        elif not d.get("item"):
            d["item"] = t.strip()
        elif not d.get("reason"):
            d["reason"] = t.strip()
        return self._return_next()

    # ---- size flow
    def do_size(self, t):
        ids = self.state.get("last_products") or []
        pid = ids[0] if len(ids) == 1 else None
        cat = parse_category(t)
        if not cat and pid:
            p = catalogue.find_product(pid)
            cat = p.category.top_level.name if p else ""
        h, w = parse_measures(t)
        self.start("size", category=cat, height=h, weight=w, fit=parse_fit(t), product_id=pid)
        return self._size_next()

    def _size_next(self):
        d = self.state["data"]
        if not d.get("category"):
            return self.out("Happy to help you find your size! Is it for **Men, Women or Kids**?", ["Men", "Women", "Kids"])
        if not d.get("height"):
            return self.out("What's your **height** (for example 165 cm or 5 ft 6 in)?", [])
        if not d.get("weight"):
            return self.out("And your **weight** in kg?", [])
        r = self.call("recommend_size", category=d["category"], height_cm=d["height"], weight_kg=d["weight"], fit=d.get("fit") or "regular", product_id=d.get("product_id"))
        self.reset_flow()
        if not r["ok"]:
            return self.out(r["error"], ["Recommend my size", "Talk to staff"])
        alt = f" / waist {r['alt_size']}" if r["alt_size"] else ""
        stock = ""
        if "units_in_stock_for_this_size" in r:
            u = r["units_in_stock_for_this_size"]
            stock = f" {r['product']} has {u} in stock in this size." if u else f" Sadly {r['product']} is out of stock in this size."
        return self.out(f"Your best fit is **Size {r['size']}{alt}** ({r['fit']} fit). {r['note']}{stock}", ["View my bag", "Show popular picks", "Recommend my size"])

    def flow_size(self, t):
        d = self.state["data"]
        if not d.get("category"):
            c = parse_category(t)
            if not c or (len(t.split()) > 2 and has_product_word(t)):  # "show me kids t-shirts" = new topic
                return None if detect_intent(t) not in ("unknown",) else self.out("Please choose Men, Women or Kids.", ["Men", "Women", "Kids"])
            d["category"] = c
        else:
            h, w = parse_measures(t)
            nums = re.findall(r"\d{1,3}(?:\.\d)?", t)
            if not d.get("height"):
                d["height"] = h or (float(nums[0]) if nums and not w else None)
                if w and not d.get("weight"):
                    d["weight"] = w
            elif not d.get("weight"):
                d["weight"] = w or (float(nums[0]) if nums else None)
            if h is None and w is None and not nums:
                return None if detect_intent(t) not in ("unknown",) else self.out("Please reply with a number.", [])
            if d.get("height") and not d.get("weight") and w:
                d["weight"] = w
        f = parse_fit(t)
        if f:
            d["fit"] = f
        return self._size_next()


def respond(conv, text, impls):
    return Engine(conv, impls).respond(text)
