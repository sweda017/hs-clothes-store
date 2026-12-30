"""Tools for the OWNER chatbot: reports for every business question + shop-management actions.

Gemini picks a tool; Django runs it on the database; the result goes back to Gemini (or straight to the
offline engine). Reports are shown as cards in the chat.
"""
from .models import CustomerOrder, Product, ProductVariant, ReturnRequest
from .services import discounts
from .services import catalogue
from . import serializers as ser
from .services import admin_ops as ops
from .services import analytics as an
from .services.errors import ServiceError

S, I, N, B = "STRING", "INTEGER", "NUMBER", "BOOLEAN"
CATEGORY_LABEL = {"sales": "Sales", "product": "Products", "inventory": "Inventory", "customer": "Customers", "order": "Orders",
                  "profit": "Profit", "returns": "Returns & refunds", "marketing": "Marketing & discounts", "feedback": "Customer feedback", "business": "Business performance"}


def _obj(props, required=()):
    return {"type": "OBJECT", "properties": props, "required": list(required)}


def _report_decl(cat):
    topics = an.TOPICS[cat]
    listing = "; ".join(f"{tid} = {q}" for tid, (_, q) in topics.items())
    return {"name": f"{cat}_report", "description": f"{CATEGORY_LABEL[cat]} questions. Choose the topic that matches the owner's question. {listing}",
            "parameters": _obj({"topic": {"type": S, "enum": list(topics)}}, ["topic"])}


TOOL_DECLARATIONS = [_report_decl(c) for c in an.TOPICS] + [
    {"name": "get_product_details", "description": "Look up one named HS Clothes Store product in the live database. Use this for any question asking the price, cost, category, colour, stock, sizes, SKU, or details of a specific product. Pass the product name, not the whole question.", "parameters": _obj({"product": {"type": S, "description": "Product name or distinctive part of its name"}}, ["product"])},
    {"name": "rank_catalogue_prices", "description": "Find the most expensive or cheapest active products using current database prices. Use for owner questions like what costs the most, cheapest products, price range or price ranking.", "parameters": _obj({"order": {"type": S, "enum": ["highest", "lowest"]}, "limit": {"type": I}}, ["order"])},
    {"name": "show_dashboard", "description": "Dashboard of revenue, profit, orders and stock (units, low, out of stock). Use when the owner asks for the dashboard or an overview of stocks and revenue.", "parameters": _obj({})},
    {"name": "stock_list", "description": "List stock per size for one product, or for all products filtered by status.",
     "parameters": _obj({"product": {"type": S, "description": "Optional product name"}, "status": {"type": S, "description": "all, low or out"}})},
    {"name": "add_product", "description": "Add a new product to the store. Needs name, category (Men/Women/Kids), type (e.g. Dresses, Jeans), selling price and sizes with stock. Ask for any missing detail one at a time. Cost price is needed for profit reports.",
     "parameters": _obj({"name": {"type": S}, "category": {"type": S, "description": "Men, Women or Kids"}, "sub_category": {"type": S, "description": "e.g. Dresses, Jeans, T-Shirts"},
                         "price": {"type": N, "description": "Selling price in INR"}, "cost_price": {"type": N, "description": "Cost per piece in INR"}, "colour": {"type": S},
                         "sizes": {"type": S, "description": "Sizes with stock, e.g. 'S:5, M:10, L:8'"}, "brand": {"type": S}, "description": {"type": S}, "badge": {"type": S}},
                        ["name", "category", "sub_category", "price", "sizes"])},
    {"name": "update_product", "description": "Change a product's price, cost price, name, badge, or hide/show it on the website. Hiding (active=false) needs confirmed=true after the owner agrees.",
     "parameters": _obj({"product": {"type": S}, "price": {"type": N}, "cost_price": {"type": N}, "name": {"type": S}, "badge": {"type": S},
                         "active": {"type": B, "description": "false hides the product from the store"}, "confirmed": {"type": B}}, ["product"])},
    {"name": "set_stock", "description": "Set the exact stock of one product size (e.g. 'set Black Casual Dress size M to 20').",
     "parameters": _obj({"product": {"type": S}, "size": {"type": S}, "quantity": {"type": I}}, ["product", "size", "quantity"])},
    {"name": "add_stock", "description": "Add (positive) or remove (negative) units from the stock of one product size, e.g. after a restock delivery.",
     "parameters": _obj({"product": {"type": S}, "size": {"type": S}, "units": {"type": I}}, ["product", "size", "units"])},
    {"name": "add_size", "description": "Add a new size to an existing product with starting stock.",
     "parameters": _obj({"product": {"type": S}, "size": {"type": S}, "quantity": {"type": I}}, ["product", "size"])},
    {"name": "update_order_status", "description": "Move an order to packed, shipped, delivered or cancelled. Cancelling restores stock and needs confirmed=true after the owner agrees.",
     "parameters": _obj({"reference_code": {"type": S, "description": "e.g. HS-8492"}, "status": {"type": S}, "confirmed": {"type": B}}, ["reference_code", "status"])},
    {"name": "update_return_status", "description": "Approve, complete or reject a return / exchange request (code like RR-1234).",
     "parameters": _obj({"reference_code": {"type": S}, "status": {"type": S, "description": "approved, completed or rejected"}}, ["reference_code", "status"])},
    {"name": "create_discount", "description": "Create or update a discount campaign / coupon code with a percentage.",
     "parameters": _obj({"code": {"type": S}, "name": {"type": S}, "percent": {"type": I}, "active": {"type": B}}, ["code", "percent"])},
    {"name": "set_category_discount", "description": "Set or remove (percent 0) a product discount for a whole category. Use this, not create_discount, when the discount is for a category and no coupon code is given.",
     "parameters": _obj({"category": {"type": S, "description": "Men, Women, Kids, a type such as Kurtas, 'Women > Kurtas', or 'all'"}, "percent": {"type": I}}, ["category", "percent"])},
    {"name": "add_faq", "description": "Add a question and answer to the store FAQs shown to customers.",
     "parameters": _obj({"question": {"type": S}, "answer": {"type": S}}, ["question", "answer"])},
]


def _card(r):
    return {"type": "report", **r}


def build_admin_impls(conversation):
    state = conversation.state

    def confirm_gate(key, confirmed, message):
        """Server-side two-step confirmation for risky actions."""
        if not confirmed or state.get("admin_confirm") != key:
            state["admin_confirm"] = key
            conversation.save(update_fields=["state"])
            return {"ok": True, "needs_confirmation": True, "message": message + " Ask the owner to confirm, then call again with confirmed=true."}
        state.pop("admin_confirm", None)
        conversation.save(update_fields=["state"])
        return None

    def safe(fn):
        def run(**kw):
            try:
                return fn(**kw)
            except ServiceError as e:
                return {"ok": False, "error": e.message}
        run.__name__ = fn.__name__
        return run

    def make_report(cat):
        def report(topic):
            if topic not in an.TOPICS[cat]:
                return {"ok": False, "error": "Unknown topic."}
            r = an.run(cat, topic)
            return {"ok": True, "category": cat, "topic": topic, **{k: r[k] for k in ("headline", "kpis", "table", "bars", "note")}, "_cards": [_card(r)]}
        report.__name__ = f"{cat}_report"
        return report

    def show_dashboard():
        d = an.dashboard()
        r = an.rep("Here is your dashboard.", [("Revenue", an.inr(d["revenue"])), ("Profit", an.inr(d["profit"])), ("Today's sales", an.inr(d["today_sales"])), ("This month", an.inr(d["month_sales"])),
                                              ("Orders", d["orders"]), ("Units in stock", d["units_in_stock"]), ("Low stock", d["low_stock"]), ("Out of stock", d["out_of_stock"]),
                                              ("Orders to ship", d["pending_orders"]), ("Open returns", d["open_returns"])], bars=[(x["label"], x["value"]) for x in d["categories"]],
                   note="Bars: revenue by category.")
        return {"ok": True, **{k: r[k] for k in ("headline", "kpis")}, "_cards": [_card(r)]}

    def stock_list(product="", status="all"):
        vs = ProductVariant.objects.select_related("product").order_by("product__name", "id")
        if product:
            vs = [v for v in vs if v.product_id == ops.find_product(product).id]
        vs = [v for v in vs if status != "low" or 0 < v.stock_quantity <= an.LOW]
        vs = [v for v in vs if status != "out" or v.stock_quantity == 0]
        rows = [(v.product.name, v.size, v.colour, v.stock_quantity, "Out" if not v.stock_quantity else "Low" if v.stock_quantity <= an.LOW else "In stock") for v in vs]
        r = an.rep(f"{len(rows)} stock lines.", cols=["Product", "Size", "Colour", "Stock", "Status"], rows=rows[:40], note="Showing the first 40." if len(rows) > 40 else "")
        return {"ok": True, "lines": len(rows), "headline": r["headline"], "_cards": [_card(r)]}

    def add_product(name, category, sub_category, price, sizes, cost_price=0, colour="", brand="HS Originals", description="", badge=""):
        p = ops.create_product(name, category, sub_category, price, cost_price, colour, sizes, brand, description, badge)
        v = list(p.variants.all())
        r = an.rep(f"Added {p.name} to {p.category.top_level.name} › {p.category.name} at {an.inr(p.price)}.", [("Price", an.inr(p.price)), ("Cost", an.inr(p.cost_price)), ("Units", sum(x.stock_quantity for x in v))],
                   cols=["Size", "Stock", "SKU"], rows=[(x.size, x.stock_quantity, x.sku) for x in v], note="Add a photo from Admin → Catalog." if not p.image else "")
        return {"ok": True, "added": p.name, "product_id": p.id, "_cards": [_card(r)]}

    def update_product(product, price=None, cost_price=None, name=None, badge=None, active=None, confirmed=False):
        p = ops.find_product(product)
        if active is False and p.is_active:
            gate = confirm_gate(f"hide:{p.id}", confirmed, f"Hide {p.name} from the store?")
            if gate:
                return gate
        p, changed = ops.update_product(p, price=price, cost_price=cost_price, name=name, badge=badge, is_active=active)
        if not changed:
            return {"ok": False, "error": "Tell me what to change: price, cost price, name, badge, or hide/show."}
        r = an.rep(f"Updated {p.name}: {', '.join(c.replace('_', ' ') for c in changed)}.", [("Price", an.inr(p.price)), ("Cost", an.inr(p.cost_price)), ("Visible", "Yes" if p.is_active else "Hidden")])
        return {"ok": True, "product": p.name, "changed": changed, "_cards": [_card(r)]}

    def _stock_result(v, old, new):
        r = an.rep(f"{v.product.name} size {v.size}: stock {old} → {new}.", [("Before", old), ("Now", new)])
        return {"ok": True, "product": v.product.name, "size": v.size, "old_stock": old, "new_stock": new, "_cards": [_card(r)]}

    def set_stock(product, size, quantity):
        v = ops.get_variant(ops.find_product(product), size)
        return _stock_result(v, *ops.set_stock(v, quantity=quantity))

    def add_stock(product, size, units):
        v = ops.get_variant(ops.find_product(product), size)
        return _stock_result(v, *ops.set_stock(v, delta=int(units)))

    def add_size(product, size, quantity=0):
        p = ops.find_product(product)
        v = ops.add_variant(p, size, quantity)
        r = an.rep(f"Added size {v.size} to {p.name} with {v.stock_quantity} units.", [("SKU", v.sku), ("Stock", v.stock_quantity)])
        return {"ok": True, "_cards": [_card(r)]}

    def update_order_status(reference_code, status, confirmed=False):
        o = CustomerOrder.objects.filter(reference_code=str(reference_code).upper().strip()).first()
        if not o:
            return {"ok": False, "error": f"No order with code {reference_code}."}
        if (status or "").lower() == "cancelled":
            gate = confirm_gate(f"cancel:{o.id}", confirmed, f"Cancel {o.reference_code} and put its items back in stock?")
            if gate:
                return gate
        o = ops.set_order_status(o, status)
        r = an.rep(f"{o.reference_code} is now {o.get_order_status_display()}.", [("Order", o.reference_code), ("Status", o.get_order_status_display()), ("Tracking", o.tracking_number or "-")])
        return {"ok": True, "reference_code": o.reference_code, "status": o.order_status, "tracking_number": o.tracking_number, "_cards": [_card(r)]}

    def update_return_status(reference_code, status):
        x = ReturnRequest.objects.filter(reference_code=str(reference_code).upper().strip()).first()
        if not x:
            return {"ok": False, "error": f"No return request with code {reference_code}."}
        ops.set_return_status(x, (status or "").lower())
        r = an.rep(f"{x.reference_code} is now {x.get_status_display()}.")
        return {"ok": True, "reference_code": x.reference_code, "status": x.status, "_cards": [_card(r)]}

    def create_discount(code, percent, name="", active=True):
        c = ops.save_campaign(code, name, percent, active)
        r = an.rep(f"Coupon {c.code}: {c.discount_percent}% off ({'active' if c.is_active else 'paused'}).")
        return {"ok": True, "code": c.code, "_cards": [_card(r)]}

    def set_category_discount(category, percent):
        n = discounts.set_category_discount(category, percent)
        label = "all categories" if category == "all" else category.replace(">", "›")
        msg = f"{percent}% discount applied to {n} product(s) in {label}." if int(percent) else f"Discount removed from {n} product(s) in {label}."
        return {"ok": True, "products": n, "message": msg, "_cards": [_card(an.rep(msg + " See the Discount column in Catalog."))]}

    def add_faq(question, answer):
        f = ops.save_faq(question, answer)
        return {"ok": True, "faq": f.question, "_cards": [_card(an.rep("FAQ added. Customers can now get this answer in the chatbot."))]}

    def get_product_details(product):
        """Return live catalogue facts for a specific product, including its selling price."""
        raw = str(product or "").strip().strip("?!. ,")
        if not raw:
            return {"ok": False, "error": "Please provide the product name."}

        # Prefer exact name matching; then use the catalogue's typo-tolerant search.
        p = Product.objects.filter(name__iexact=raw).select_related("category", "category__parent", "brand").prefetch_related("variants").first()
        if not p:
            hits = catalogue.search_products(query=raw, in_stock_only=False, limit=5)
            if hits:
                # Avoid returning an unrelated product when the query is ambiguous.
                p = hits[0]
        if not p:
            return {"ok": False, "error": f"I couldn't find '{raw}' in the product catalogue. Please check the product name or search the catalogue."}

        variants = list(p.variants.all())
        total_stock = sum(v.stock_quantity for v in variants)
        rows = [(v.size, v.colour, v.stock_quantity, v.sku) for v in variants]
        category = p.category.name
        if p.category.parent_id:
            category = f"{p.category.parent.name} › {category}"
        report = an.rep(
            f"{p.name} selling price: {an.inr(p.price)}.",
            [("Selling price", an.inr(p.price)), ("Cost price", an.inr(p.cost_price)),
             ("Category", category), ("Colour", p.colour_family),
             ("Total units in stock", total_stock), ("Catalogue status", "Active" if p.is_active else "Hidden")],
            cols=["Size", "Colour", "Units in stock", "SKU"], rows=rows,
        )
        return {"ok": True, "name": p.name, "selling_price": an.inr(p.price),
                "cost_price": an.inr(p.cost_price), "category": category,
                "colour": p.colour_family, "total_stock": total_stock,
                "variants": [{"size": v.size, "colour": v.colour, "stock": v.stock_quantity, "sku": v.sku} for v in variants],
                "headline": report["headline"], "_cards": [_card(report)]}

    def rank_catalogue_prices(order="highest", limit=5):
        sort = "price_desc" if order == "highest" else "price_asc"
        items = catalogue.search_products(in_stock_only=False, limit=max(1, min(int(limit or 5), 20)), sort_by=sort)
        rows = [(p.name, p.category.top_level.name, an.inr(p.price), sum(v.stock_quantity for v in p.variants.all())) for p in items]
        report = an.rep("Catalogue price ranking (active products).", cols=["Product", "Category", "Selling price", "Units in stock"], rows=rows)
        return {"ok": True, "order": order, "count": len(items), "headline": report["headline"],
                "products": [{"name": p.name, "price": an.inr(p.price)} for p in items],
                "_cards": [_card(report)]}

    impls = {f"{c}_report": make_report(c) for c in an.TOPICS}
    impls.update({f.__name__: safe(f) for f in (get_product_details, rank_catalogue_prices, show_dashboard, stock_list, add_product, update_product, set_stock, add_stock, add_size,
                                                  update_order_status, update_return_status, create_discount, set_category_discount, add_faq)})
    return impls
