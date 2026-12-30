"""Owner actions (add products, change stock, update orders ...). Used by the admin API and the admin chatbot."""
import re
from decimal import Decimal, InvalidOperation

from django.db import transaction

from ..models import (Brand, BusinessFAQ, Campaign, ClothingCategory, CustomerOrder, OrderItem, Product,
                      ProductVariant, ReturnRequest)
from . import catalogue
from .errors import ServiceError

ORDER_STATUSES = ["placed", "packed", "shipped", "delivered", "cancelled"]
RETURN_STATUSES = ["requested", "approved", "completed", "rejected"]


def money(v, label="Price"):
    try:
        d = Decimal(str(v).replace(",", "").replace("₹", "").strip())
    except (InvalidOperation, ValueError):
        raise ServiceError(f"{label} must be a number.")
    if d < 0:
        raise ServiceError(f"{label} cannot be negative.")
    return d


def qty(v, label="Quantity"):
    try:
        n = int(float(str(v).strip()))
    except (ValueError, TypeError):
        raise ServiceError(f"{label} must be a whole number.")
    if n < 0:
        raise ServiceError(f"{label} cannot be negative.")
    return n


def find_product(ref):
    """Product by id or (misspelt) name, including hidden products."""
    if str(ref).isdigit():
        p = Product.objects.filter(id=int(ref)).first()
        if p:
            return p
    p = Product.objects.filter(name__iexact=str(ref).strip()).first()
    if p:
        return p
    hit = catalogue.search_products(query=str(ref), in_stock_only=False, limit=1)
    if not hit:
        raise ServiceError(f"I couldn't find a product called '{ref}'.", "not_found")
    return hit[0]


def get_variant(product, size, colour=None):
    size = catalogue.normalise_size(size)
    vs = [v for v in product.variants.all() if v.size.upper() == size.upper()]
    if colour:
        vs = [v for v in vs if v.colour.lower() == colour.lower()] or vs
    if not vs:
        sizes = ", ".join(v.size for v in product.variants.all()) or "none yet"
        raise ServiceError(f"{product.name} has no size {size}. Existing sizes: {sizes}. Add the size first.", "not_found")
    return vs[0]


def _sku(top, name, size):
    code = "".join(w[0] for w in re.findall(r"[A-Za-z]+", name)).upper()[:4] or "PRD"
    base = f"HS-{top[0].upper()}-{code}-{size}"
    sku, n = base, 2
    while ProductVariant.objects.filter(sku=sku).exists():
        sku, n = f"{base}-{n}", n + 1
    return sku


def parse_sizes(value):
    """{'S': 5} or 'S:5, M:10' -> {'S': 5, 'M': 10}"""
    if isinstance(value, dict):
        pairs = value.items()
    else:
        pairs = [x.split(":") for x in re.split(r"[,;\s]+", str(value or "").strip()) if ":" in x]
    out = {}
    for k, v in pairs:
        out[catalogue.normalise_size(str(k))] = qty(v, f"Stock for size {k}")
    return out


@transaction.atomic
def create_product(name, category, sub_category, price, cost_price=0, colour="", sizes=None, brand="HS Originals",
                   description="", badge="", image=None):
    name = (name or "").strip()
    if len(name) < 2:
        raise ServiceError("Please give the product a name.")
    if Product.objects.filter(name__iexact=name).exists():
        raise ServiceError(f"A product named '{name}' already exists. Update it instead.", "duplicate")
    top = ClothingCategory.objects.filter(parent=None, name__iexact=(category or "").strip()).first()
    if not top:
        raise ServiceError("Category must be Men, Women or Kids.")
    sub_name = (sub_category or "").strip() or top.name
    sub, _ = ClothingCategory.objects.get_or_create(parent=top, name=sub_name.title())
    brand_obj, _ = Brand.objects.get_or_create(name=(brand or "HS Originals").strip(), defaults={"city": "Chennai"})
    colour = (colour or "").strip().title() or "Black"
    p = Product.objects.create(category=sub, brand=brand_obj, name=name, description=description or "", price=money(price),
                               cost_price=money(cost_price or 0, "Cost price"), colour_family=colour, badge=badge or "")
    if image:
        p.image.save(image.name, image, save=True)
    for size, n in parse_sizes(sizes or {"M": 0}).items():
        ProductVariant.objects.create(product=p, size=size, colour=colour, stock_quantity=n, sku=_sku(top.name, name, size))
    return p


@transaction.atomic
def update_product(p, **f):
    changed = []
    for key in ("name", "description", "badge", "colour_family"):
        if f.get(key) is not None:
            setattr(p, key, str(f[key]).strip()); changed.append(key)
    for key in ("price", "cost_price"):
        if f.get(key) not in (None, ""):
            setattr(p, key, money(f[key], key.replace("_", " ").capitalize())); changed.append(key)
    if f.get("is_active") is not None:
        p.is_active = bool(f["is_active"]); changed.append("is_active")
    if f.get("category") and f.get("sub_category") is not None:
        top = ClothingCategory.objects.filter(parent=None, name__iexact=f["category"]).first()
        if not top:
            raise ServiceError("Category must be Men, Women or Kids.")
        p.category, _ = ClothingCategory.objects.get_or_create(parent=top, name=(f["sub_category"] or top.name).title()); changed.append("category")
    if f.get("brand"):
        p.brand, _ = Brand.objects.get_or_create(name=f["brand"].strip(), defaults={"city": "Chennai"}); changed.append("brand")
    if f.get("image"):
        p.image.save(f["image"].name, f["image"], save=False); changed.append("image")
    p.save()
    if "cost_price" in changed:  # fill in cost on older sales so profit reports are right
        OrderItem.objects.filter(variant__product=p, unit_cost=0).update(unit_cost=p.cost_price)
    return p, changed


def set_stock(variant, quantity=None, delta=None):
    new = qty(quantity) if quantity is not None else variant.stock_quantity + int(delta)
    if new < 0:
        raise ServiceError(f"Stock can't go below 0 (only {variant.stock_quantity} in stock).")
    old, variant.stock_quantity = variant.stock_quantity, new
    variant.save(update_fields=["stock_quantity"])
    return old, new


def add_variant(product, size, quantity=0, colour=None):
    size = catalogue.normalise_size(size)
    if not size:
        raise ServiceError("Please give a size.")
    colour = (colour or product.colour_family).strip().title()
    if ProductVariant.objects.filter(product=product, size__iexact=size, colour__iexact=colour).exists():
        raise ServiceError(f"{product.name} already has size {size} in {colour}.", "duplicate")
    return ProductVariant.objects.create(product=product, size=size, colour=colour, stock_quantity=qty(quantity),
                                         sku=_sku(product.category.top_level.name, product.name, size))


@transaction.atomic
def set_order_status(order, status):
    status = (status or "").lower()
    if status not in ORDER_STATUSES:
        raise ServiceError(f"Status must be one of: {', '.join(ORDER_STATUSES)}.")
    if order.order_status == status:
        raise ServiceError(f"{order.reference_code} is already {status}.")
    if order.order_status in ("delivered", "cancelled"):
        raise ServiceError(f"{order.reference_code} is already {order.order_status} and can't be changed.")
    if status == "cancelled":  # put the stock back
        if order.order_status == "shipped":
            raise ServiceError("A shipped order can't be cancelled; wait for delivery and use a return.")
        for i in order.items.select_related("variant"):
            ProductVariant.objects.filter(pk=i.variant_id).update(stock_quantity=i.variant.stock_quantity + i.quantity)
    order.order_status = status
    order.save()
    return order


def set_return_status(r, status):
    if status not in RETURN_STATUSES:
        raise ServiceError(f"Status must be one of: {', '.join(RETURN_STATUSES)}.")
    r.status = status
    r.save(update_fields=["status"])
    return r


def save_campaign(code, name, percent, active=True):
    code = re.sub(r"[^A-Z0-9]", "", (code or "").upper())[:20]
    if len(code) < 3:
        raise ServiceError("Coupon code needs at least 3 letters or digits.")
    pc = qty(percent, "Discount")
    if not 1 <= pc <= 90:
        raise ServiceError("Discount must be between 1 and 90 percent.")
    c, _ = Campaign.objects.update_or_create(code=code, defaults={"name": name or code, "discount_percent": pc, "is_active": bool(active)})
    return c


def save_faq(question, answer, faq=None):
    if len((question or "").strip()) < 5 or len((answer or "").strip()) < 3:
        raise ServiceError("Please give both a question and an answer.")
    faq = faq or BusinessFAQ()
    faq.question, faq.answer = question.strip()[:200], answer.strip()
    faq.save()
    return faq
