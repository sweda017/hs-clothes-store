from decimal import Decimal

from django.db import transaction

from ..models import Cart, CartItem, ProductVariant
from .catalogue import normalise_size
from .errors import ServiceError

MAX_PER_LINE = 10


def get_cart(session_id):
    cart = Cart.objects.filter(session_id=session_id, status=Cart.Status.ACTIVE).first()
    return cart or Cart.objects.create(session_id=session_id)


def resolve_variant(product, size, colour=None):
    size = normalise_size(size)
    variants = [v for v in product.variants.all() if v.size.upper() == size or v.size.upper() == size.replace("Y", "Y")]
    if colour:
        by_colour = [v for v in variants if v.colour.lower() == colour.lower()]
        variants = by_colour or variants
    return variants[0] if variants else None


@transaction.atomic
def add_item(session_id, variant_id, quantity=1):
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise ServiceError("Quantity must be a number.")
    if quantity < 1 or quantity > MAX_PER_LINE:
        raise ServiceError(f"You can add between 1 and {MAX_PER_LINE} pieces at a time.")
    variant = ProductVariant.objects.select_related("product").filter(
        id=variant_id, product__is_active=True).first()
    if not variant:
        raise ServiceError("That item could not be found.", "not_found")
    cart = get_cart(session_id)
    item = cart.items.filter(variant=variant).first()
    new_qty = (item.quantity if item else 0) + quantity
    if variant.stock_quantity <= 0:
        raise ServiceError(f"Sorry, {variant.product.name} in size {variant.size} is out of stock.", "out_of_stock")
    if new_qty > variant.stock_quantity:
        raise ServiceError(
            f"Only {variant.stock_quantity} piece(s) of {variant.product.name} (size {variant.size}) are in stock.",
            "insufficient_stock")
    if new_qty > MAX_PER_LINE:
        raise ServiceError(f"Maximum {MAX_PER_LINE} pieces per item.")
    if item:
        item.quantity = new_qty
        item.save(update_fields=["quantity"])
    else:
        item = CartItem.objects.create(cart=cart, variant=variant, quantity=new_qty,
                                       unit_price=variant.product.sale_price)
    return item


@transaction.atomic
def set_quantity(session_id, item_id, quantity):
    cart = get_cart(session_id)
    item = cart.items.select_related("variant__product").filter(id=item_id).first()
    if not item:
        raise ServiceError("That item is not in your bag.", "not_found")
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise ServiceError("Quantity must be a number.")
    if quantity <= 0:
        item.delete()
        return None
    if quantity > min(MAX_PER_LINE, item.variant.stock_quantity):
        raise ServiceError(f"Only {item.variant.stock_quantity} piece(s) are in stock.", "insufficient_stock")
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return item


def remove_item(session_id, item_id):
    cart = get_cart(session_id)
    deleted, _ = cart.items.filter(id=item_id).delete()
    if not deleted:
        raise ServiceError("That item is not in your bag.", "not_found")


def cart_lines(cart):
    return list(cart.items.select_related("variant__product__category__parent").all())


def cart_total(cart):
    return sum((i.unit_price * i.quantity for i in cart.items.all()), Decimal("0"))
