"""Plain-dict serializers shared by the REST API, chatbot tools and chat cards."""
from django.conf import settings

from .constants import STORE
from .services import orders as order_svc
from .services.cart import cart_lines, cart_total
from .services.sizing import size_chart


def money(value):
    value = float(value)
    return int(value) if value.is_integer() else round(value, 2)


def image_url(field):
    return f"{settings.MEDIA_URL}{field.name}" if field else ""


def product_dict(p, detail=False):
    variants = [
        {"id": v.id, "size": v.size, "colour": v.colour, "stock": v.stock_quantity, "sku": v.sku}
        for v in p.variants.all()
    ]
    top = p.category.top_level
    data = {
        "id": p.id, "name": p.name, "description": p.description, "price": money(p.sale_price), "mrp": money(p.price), "discount_percent": p.discount_percent,
        "image": image_url(p.image), "category": top.name, "sub_category": p.category.name,
        "brand": p.brand.name, "colour": p.colour_family, "colour_hex": p.colour_hex,
        "badge": p.badge, "variants": variants,
        "in_stock": any(v["stock"] > 0 for v in variants),
    }
    if detail:
        data["size_chart"] = size_chart(top)
        data["city"] = p.brand.city
    return data


def cart_dict(cart):
    items = []
    for i in cart_lines(cart):
        p = i.variant.product
        items.append({
            "id": i.id, "variant_id": i.variant_id, "product_id": p.id, "name": p.name,
            "size": i.variant.size, "colour": i.variant.colour, "category": p.category.top_level.name,
            "quantity": i.quantity, "unit_price": money(i.unit_price),
            "line_total": money(i.line_total), "image": image_url(p.image),
            "stock": i.variant.stock_quantity,
        })
    return {
        "items": items, "count": sum(i["quantity"] for i in items),
        "total": money(cart_total(cart)),
    }


def order_dict(order):
    items = [{
        "id": i.id, "name": i.variant.product.name, "size": i.variant.size,
        "colour": i.variant.colour, "quantity": i.quantity, "unit_price": money(i.unit_price),
        "image": image_url(i.variant.product.image),
    } for i in order_svc.order_items(order)]
    status = order.order_status
    keys = [k for k, _ in order_svc.STEPS]
    reached = keys.index(status) if status in keys else -1
    return {
        "reference_code": order.reference_code, "status": status,
        "status_label": order.get_order_status_display(),
        "total": money(order.total_amount), "items": items,
        "tracking_number": order.tracking_number,
        "steps": [{"key": k, "label": l, "done": idx <= reached, "current": idx == reached}
                  for idx, (k, l) in enumerate(order_svc.STEPS)],
        "note": order_svc.STATUS_NOTE.get(status, ""),
        "placed_on": order.created_at.strftime("%d %b %Y"),
        "delivery_address": order.delivery_address,
    }


def return_dict(r):
    return {
        "reference_code": r.reference_code, "type": r.request_type, "status": r.get_status_display(),
        "order": r.order.reference_code, "item": r.order_item.variant.product.name,
        "message": "Pickup will be arranged within 48 hours and our team will confirm by phone.",
    }


def store_dict():
    return dict(STORE)
