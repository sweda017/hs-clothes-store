import re

from django.db import transaction
from django.utils import timezone

from core.utils import is_valid_email, normalise_phone, random_digits

from ..models import Customer, CustomerOrder, OrderItem, ProductVariant
from .cart import cart_lines, get_cart
from .errors import ServiceError

STEPS = [("placed", "Placed"), ("packed", "Packed"), ("shipped", "Shipped"), ("delivered", "Delivered")]
STATUS_NOTE = {
    "placed": "We've received your order and are getting it ready at our Chennai store.",
    "packed": "Your order is packed and waiting for the courier pickup.",
    "shipped": "Your order is on its way. Delivery usually takes 1–5 business days depending on your city.",
    "delivered": "Delivered. We hope you love it! Returns and exchanges are open for 14 days.",
    "cancelled": "This order was cancelled.",
}
CODE_RE = re.compile(r"\bHS[-\s]?(\d{4,6})\b", re.I)


def normalise_code(text):
    m = CODE_RE.search(text or "")
    return f"HS-{m.group(1)}" if m else (text or "").strip().upper()


def _new_code():
    for length in (4, 4, 4, 5, 6):
        code = f"HS-{random_digits(length)}"
        if not CustomerOrder.objects.filter(reference_code=code).exists():
            return code
    raise ServiceError("Could not generate an order code, please try again.")


def validate_checkout(name, phone, email, address):
    name = (name or "").strip()
    address = (address or "").strip()
    phone_n = normalise_phone(phone)
    if len(name) < 2:
        raise ServiceError("Please share your full name.")
    if not phone_n:
        raise ServiceError("Please share a valid 10-digit Indian mobile number.")
    if email and not is_valid_email(email):
        raise ServiceError("That email address doesn't look right.")
    if len(address) < 10:
        raise ServiceError("Please share your full delivery address (house no., street, area, pincode).")
    return name, phone_n, (email or "").strip().lower(), address


@transaction.atomic
def create_order(session_id, name, phone, email, address):
    name, phone, email, address = validate_checkout(name, phone, email, address)
    cart = get_cart(session_id)
    lines = cart_lines(cart)
    if not lines:
        raise ServiceError("Your bag is empty.", "empty_cart")

    variants = {v.id: v for v in ProductVariant.objects.select_for_update().filter(
        id__in=[l.variant_id for l in lines])}
    for line in lines:  # re-check stock at the moment of purchase
        v = variants[line.variant_id]
        if v.stock_quantity < line.quantity:
            raise ServiceError(
                f"Sorry, only {v.stock_quantity} of {v.product.name} (size {v.size}) left. Please update your bag.",
                "insufficient_stock")

    customer = Customer.objects.filter(phone=phone).first() or Customer(phone=phone)
    customer.name = name
    if email:
        customer.email = email
    customer.save()

    order = CustomerOrder.objects.create(
        customer=customer, reference_code=_new_code(), delivery_address=address)
    total = 0
    for line in lines:
        v = variants[line.variant_id]
        v.stock_quantity -= line.quantity
        v.save(update_fields=["stock_quantity"])
        price = v.product.sale_price  # price copied at purchase time
        OrderItem.objects.create(order=order, variant=v, quantity=line.quantity, unit_price=price, unit_cost=v.product.cost_price)
        total += price * line.quantity
    order.total_amount = total
    order.save(update_fields=["total_amount"])
    cart.status = cart.Status.ORDERED
    cart.customer = customer
    cart.save(update_fields=["status", "customer"])
    return order


def verify_contact(order, contact):
    contact = (contact or "").strip()
    if not contact:
        return False
    if "@" in contact:
        return bool(order.customer.email) and order.customer.email.lower() == contact.lower()
    phone = normalise_phone(contact)
    return bool(phone) and order.customer.phone == phone


def get_verified_order(reference_code, contact):
    """Privacy rule: reference code AND the phone/email used at purchase."""
    code = normalise_code(reference_code)
    order = CustomerOrder.objects.select_related("customer").filter(reference_code=code).first()
    if not order or not verify_contact(order, contact):
        raise ServiceError(
            "I couldn't verify that order. Please check the order code and the phone number "
            "or email used at checkout.", "verification_failed")
    return order


def order_items(order):
    return order.items.select_related("variant__product").all()
