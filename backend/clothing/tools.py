"""Gemini tools for the clothing chatbot.

Each tool validates its arguments server-side, reads/writes PostgreSQL through the
services layer and returns plain JSON. Tools may attach UI cards under "_cards"; the
chat loop strips them before the result goes back to Gemini.
"""
from . import serializers as ser
from .models import Conversation, HandoffRequest
from .services import cart as cart_svc
from .services import catalogue, faq, orders, returns, sizing
from .services.errors import ServiceError

S, I, N, B = "STRING", "INTEGER", "NUMBER", "BOOLEAN"


def _obj(props, required=()):
    return {"type": "OBJECT", "properties": props, "required": list(required)}


TOOL_DECLARATIONS = [
    {"name": "search_products",
     "description": "Search, browse and filter the live catalogue. Supports category, colour, size, INR price range, result limit, and ascending/descending price sorting. Use this for cheapest, most expensive, all products and all product-finding questions.",
     "parameters": _obj({
         "query": {"type": S, "description": "Item keywords only, e.g. 'dress', 'jeans', 'kurta', 't-shirt'"},
         "category": {"type": S, "description": "Men, Women or Kids"},
         "colour": {"type": S, "description": "e.g. black, blue, red, olive"},
         "size": {"type": S, "description": "S, M, L, XL, 30, 32, 4Y, 6Y ..."},
         "min_price": {"type": N, "description": "Minimum price in INR"},
         "max_price": {"type": N, "description": "Maximum price in INR"},
         "limit": {"type": I, "description": "Maximum results: use 1 for a singular cheapest/most expensive item, the requested N for top-N, and up to 100 for all products"},
         "sort_by": {"type": S, "description": "price_asc for cheapest first, price_desc for most expensive first, newest for latest"}})},
    {"name": "get_product_details",
     "description": "Full details of one product: description, price and live stock for every size.",
     "parameters": _obj({"product_id": {"type": I}, "product_name": {"type": S}})},
    {"name": "recommend_size",
     "description": "Recommend a size from the store's SizeChart using height and weight.",
     "parameters": _obj({
         "category": {"type": S, "description": "Men, Women or Kids"},
         "height_cm": {"type": N}, "weight_kg": {"type": N},
         "chest_cm": {"type": N, "description": "Optional chest measurement"},
         "fit": {"type": S, "description": "slim, regular or relaxed (default regular)"},
         "product_id": {"type": I, "description": "Optional: check stock of this product in the recommended size"}},
         ["category", "height_cm", "weight_kg"])},
    {"name": "add_to_cart",
     "description": "Add a product in a given size to the customer's bag. Validates stock.",
     "parameters": _obj({
         "product_id": {"type": I}, "product_name": {"type": S},
         "size": {"type": S}, "colour": {"type": S}, "quantity": {"type": I}}, ["size"])},
    {"name": "view_cart", "description": "Show the customer's current bag and total.", "parameters": _obj({})},
    {"name": "remove_from_cart",
     "description": "Remove an item from the bag.",
     "parameters": _obj({"product_id": {"type": I}, "product_name": {"type": S}, "size": {"type": S}})},
    {"name": "place_order",
     "description": "Convert the bag into an order (no online payment; pay on delivery). First call with confirmed=false to get a summary; call with confirmed=true ONLY after the customer clearly confirms.",
     "parameters": _obj({
         "name": {"type": S}, "phone": {"type": S, "description": "10-digit mobile number"},
         "email": {"type": S, "description": "Optional"}, "address": {"type": S, "description": "Full delivery address with pincode"},
         "confirmed": {"type": B}}, ["name", "phone", "address", "confirmed"])},
    {"name": "get_order_status",
     "description": "Order status and tracking. Requires the order code AND the phone or email used at purchase.",
     "parameters": _obj({"reference_code": {"type": S}, "phone_or_email": {"type": S}},
                        ["reference_code", "phone_or_email"])},
    {"name": "get_return_policy", "description": "Return and exchange policy text.", "parameters": _obj({})},
    {"name": "create_return_request",
     "description": "Create a return or exchange request for a delivered order (verified with phone or email).",
     "parameters": _obj({
         "reference_code": {"type": S}, "phone_or_email": {"type": S},
         "item": {"type": S, "description": "Product name from the order"},
         "reason": {"type": S}, "type": {"type": S, "description": "return or exchange"}},
         ["reference_code", "phone_or_email", "item", "reason", "type"])},
    {"name": "get_faq",
     "description": "Answers to store questions: delivery, payment/COD, fabric care, store hours, location, contact.",
     "parameters": _obj({"question": {"type": S}}, ["question"])},
    {"name": "request_staff",
     "description": "Hand the conversation to a human stylist.",
     "parameters": _obj({"reason": {"type": S}}, ["reason"])},
]


def _brief(p):
    return {
        "id": p.id, "name": p.name, "price_inr": ser.money(p.sale_price), "list_price_inr": ser.money(p.price), "discount_percent": p.discount_percent, "category": p.category.top_level.name,
        "type": p.category.name, "colour": p.colour_family,
        "sizes_in_stock": [v.size for v in p.variants.all() if v.stock_quantity > 0],
        "sizes_out_of_stock": [v.size for v in p.variants.all() if v.stock_quantity == 0],
    }


def build_tool_impls(conversation: Conversation):
    session_id = conversation.session_id

    def remember(products):
        conversation.state["last_products"] = [p.id for p in products]
        conversation.save(update_fields=["state"])

    def cart_card():
        return {"type": "cart", "cart": ser.cart_dict(cart_svc.get_cart(session_id))}

    def search_products(query="", category="", colour="", size="", min_price=None, max_price=None, limit=5, sort_by=""):
        try:
            safe_limit = max(1, min(int(limit or 5), 100))
            if sort_by not in ("", "price_asc", "price_desc", "newest"):
                sort_by = ""
            found = catalogue.search_products(query, category, colour, size, min_price, max_price, limit=safe_limit, sort_by=sort_by)
        except Exception:
            return {"ok": False, "error": "Invalid search filters."}
        if not found:
            alts = catalogue.popular_products(3)
            return {"ok": True, "count": 0,
                    "message": "No in-stock product matches these filters.",
                    "popular_alternatives": [_brief(p) for p in alts],
                    "_cards": [{"type": "products", "items": [ser.product_dict(p) for p in alts]}]}
        remember(found)
        return {"ok": True, "count": len(found), "products": [_brief(p) for p in found],
                "_cards": [{"type": "products", "items": [ser.product_dict(p) for p in found]}]}

    def get_product_details(product_id=None, product_name=None):
        p = catalogue.find_product(product_id, product_name)
        if not p:
            return {"ok": False, "error": "Product not found."}
        remember([p])
        d = _brief(p)
        d.update({"ok": True, "description": p.description, "stock_by_size": {v.size: v.stock_quantity for v in p.variants.all()}})
        d["_cards"] = [{"type": "products", "items": [ser.product_dict(p)]}]
        return d

    def recommend_size(category, height_cm, weight_kg, chest_cm=None, fit="regular", product_id=None):
        try:
            r = sizing.recommend_size(category, height_cm, weight_kg, chest_cm, fit)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        card = {"type": "size", "result": r}
        out = {"ok": True, **{k: r[k] for k in ("category", "size", "alt_size", "fit", "note")}}
        p = catalogue.find_product(product_id) if product_id else None
        if p:
            units = sizing.stock_for_size(p, r["size"], r["alt_size"])
            out["product"] = p.name
            out["units_in_stock_for_this_size"] = units
            card["product"] = {"id": p.id, "name": p.name, "units": units}
        out["_cards"] = [card]
        return out

    def _resolve(product_id, product_name):
        p = catalogue.find_product(product_id, product_name)
        if not p and not product_id and not product_name:
            ids = conversation.state.get("last_products") or []
            p = catalogue.find_product(ids[0]) if len(ids) == 1 else None
        return p

    def add_to_cart(size, product_id=None, product_name=None, colour=None, quantity=1):
        p = _resolve(product_id, product_name)
        if not p:
            return {"ok": False, "error": "Which product would you like? Please search first or give the product name."}
        v = cart_svc.resolve_variant(p, size, colour)
        if not v:
            return {"ok": False, "error": f"{p.name} is not available in size {size}.",
                    "available_sizes": [x.size for x in p.variants.all() if x.stock_quantity > 0]}
        try:
            cart_svc.add_item(session_id, v.id, quantity)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        c = ser.cart_dict(cart_svc.get_cart(session_id))
        return {"ok": True, "added": f"{p.name} (size {v.size})", "bag_count": c["count"],
                "bag_total_inr": c["total"], "_cards": [{"type": "cart", "cart": c}]}

    def view_cart():
        c = ser.cart_dict(cart_svc.get_cart(session_id))
        return {"ok": True, "empty": not c["items"], "items": [
            {"name": i["name"], "size": i["size"], "qty": i["quantity"], "line_total_inr": i["line_total"]}
            for i in c["items"]], "total_inr": c["total"], "_cards": [{"type": "cart", "cart": c}]}

    def remove_from_cart(product_id=None, product_name=None, size=None):
        cart = cart_svc.get_cart(session_id)
        lines = cart_svc.cart_lines(cart)
        p = catalogue.find_product(product_id, product_name) if (product_id or product_name) else None
        hits = [l for l in lines if (not p or l.variant.product_id == p.id)
                and (not size or l.variant.size.upper() == str(size).upper())]
        if not hits:
            return {"ok": False, "error": "I couldn't find that item in the bag."}
        name = hits[0].variant.product.name
        cart_svc.remove_item(session_id, hits[0].id)
        return {"ok": True, "removed": name, "_cards": [cart_card()]}

    def place_order(name, phone, address, confirmed=False, email=""):
        try:
            n, ph, em, ad = orders.validate_checkout(name, phone, email, address)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        cart = cart_svc.get_cart(session_id)
        if not cart.items.exists():
            return {"ok": False, "error": "The bag is empty."}
        key = f"{n}|{ph}|{ad}|{ser.cart_dict(cart)['total']}"
        if not confirmed or conversation.state.get("order_preview") != key:
            conversation.state["order_preview"] = key  # server-side two-step confirmation
            conversation.save(update_fields=["state"])
            c = ser.cart_dict(cart)
            return {"ok": True, "needs_confirmation": True, "total_inr": c["total"],
                    "message": "Summary shown. Ask the customer to confirm, then call place_order again with confirmed=true.",
                    "deliver_to": ad, "phone": ph, "_cards": [{"type": "cart", "cart": c}]}
        try:
            order = orders.create_order(session_id, n, ph, em, ad)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        conversation.state.pop("order_preview", None)
        conversation.customer = order.customer
        conversation.save(update_fields=["state", "customer"])
        d = ser.order_dict(order)
        return {"ok": True, "order_placed": True, "reference_code": order.reference_code,
                "total_inr": d["total"], "payment": "Pay on delivery", "_cards": [{"type": "order", "order": d}]}

    def get_order_status(reference_code, phone_or_email):
        try:
            order = orders.get_verified_order(reference_code, phone_or_email)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        d = ser.order_dict(order)
        return {"ok": True, "reference_code": d["reference_code"], "status": d["status_label"],
                "tracking_number": d["tracking_number"] or None, "note": d["note"],
                "items": [f"{i['name']} ({i['size']})" for i in d["items"]], "total_inr": d["total"],
                "_cards": [{"type": "order", "order": d}]}

    def get_return_policy():
        pol = returns.policy()
        return {"ok": True, "window_days": pol["window_days"], "points": pol["points"],
                "_cards": [{"type": "policy", "policy": pol}]}

    def create_return_request(reference_code, phone_or_email, item, reason, type):  # noqa: A002
        try:
            r = returns.create_return(reference_code, phone_or_email, item, type, reason)
        except ServiceError as e:
            return {"ok": False, "error": e.message}
        d = ser.return_dict(r)
        return {"ok": True, "request_code": r.reference_code, "type": d["type"], "item": d["item"],
                "next": d["message"], "_cards": [{"type": "return", "request": d}]}

    def get_faq(question):
        hits = faq.search_faq(question)
        info = faq.store_info()
        if not hits:
            return {"ok": True, "found": False, "store_info": info}
        return {"ok": True, "found": True, "store_info": info,
                "answers": [{"q": f.question, "a": f.answer} for f in hits]}

    def request_staff(reason):
        h = HandoffRequest.objects.create(conversation=conversation, reason=str(reason)[:300])
        conversation.status = Conversation.Status.HANDOFF
        conversation.save(update_fields=["status"])
        info = faq.store_info()
        return {"ok": True, "handoff_code": h.reference_code,
                "message": f"Our team will reach out soon (store hours {info['hours']}).",
                "_cards": [{"type": "handoff", "code": h.reference_code, "hours": info["hours"]}]}

    return {f.__name__: f for f in (
        search_products, get_product_details, recommend_size, add_to_cart, view_cart,
        remove_from_cart, place_order, get_order_status, get_return_policy,
        create_return_request, get_faq, request_staff)}
