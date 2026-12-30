from datetime import timedelta

from django.utils import timezone

from core.utils import random_digits

from ..constants import RETURN_POLICY
from ..models import ReturnRequest
from .errors import ServiceError
from .orders import get_verified_order, order_items


def policy():
    return RETURN_POLICY


def _code():
    for _ in range(10):
        code = f"RR-{random_digits(4)}"
        if not ReturnRequest.objects.filter(reference_code=code).exists():
            return code
    return f"RR-{random_digits(6)}"


def create_return(reference_code, contact, item, request_type, reason):
    order = get_verified_order(reference_code, contact)
    request_type = (request_type or "").lower()
    if request_type not in ("return", "exchange"):
        raise ServiceError("Please choose Return or Exchange.")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise ServiceError("Please tell us briefly why you'd like to return or exchange it.")
    if order.order_status != "delivered" or not order.delivered_at:
        raise ServiceError(
            f"Order {order.reference_code} is '{order.order_status}'. Returns and exchanges open once it is delivered.",
            "not_delivered")
    days = RETURN_POLICY["window_days"]
    if timezone.now() - order.delivered_at > timedelta(days=days):
        raise ServiceError(f"The {days}-day return window for this order has closed.", "window_closed")

    items = list(order_items(order))
    wanted = str(item or "").strip().lower()
    match = None
    if wanted.isdigit():
        match = next((i for i in items if i.id == int(wanted)), None)
    if not match and wanted:
        match = next((i for i in items if wanted in i.variant.product.name.lower()
                      or i.variant.product.name.lower() in wanted), None)
    if not match and len(items) == 1 and not wanted:
        match = items[0]
    if not match:
        names = ", ".join(i.variant.product.name for i in items)
        raise ServiceError(f"I couldn't find that item in this order. Items in it: {names}.", "item_not_found")
    if ReturnRequest.objects.filter(order_item=match).exclude(status="rejected").exists():
        raise ServiceError("A request for this item already exists. Our team will contact you shortly.", "duplicate")
    return ReturnRequest.objects.create(
        order=order, order_item=match, reference_code=_code(),
        request_type=request_type, reason=reason[:300])
