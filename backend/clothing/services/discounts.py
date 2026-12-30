"""Category-wise discounts, and the chat command that sets them."""
import re

from ..models import CartItem, ClothingCategory, Product


def set_category_discount(category, percent):
    percent = int(percent)
    if not 0 <= percent <= 90:
        raise ValueError("Discount must be between 0 and 90%.")
    want = str(category).strip().lower()
    items = Product.objects.select_related("category__parent")
    if want != "all":
        parts = [w.strip() for w in re.split(r"[›>/]", want)]
        items = [p for p in items if all(x in (p.category.name.lower(), p.category.top_level.name.lower()) for x in parts)]
    items = list(items)
    if not items:
        raise ValueError(f"No products found in {category}.")
    for p in items:
        p.discount_percent = percent
        p.save(update_fields=["discount_percent"])
        CartItem.objects.filter(variant__product=p, cart__status="active").update(unit_price=p.sale_price)
    return len(items)


def parse_discounts(text):
    """[(category, percent or None)] for a discount command, else []."""
    low = text.lower()
    remove = bool(re.search(r"\b(remove|clear|stop|end|cancel)\b", low))
    if not re.search(r"\bdiscounts?\b|% ?off\b", low) or re.search(r"\b(coupon|code)\b", low):
        return []
    if not remove and not re.search(r"\d ?%|\b(give|apply|set|add|put)\b", low):
        return []  # a question about discounts, not a command
    cats = list(ClothingCategory.objects.select_related("parent"))
    tops = {c.name.lower(): c.name for c in cats if not c.parent}
    subs = {c.name.lower(): c.name for c in cats if c.parent}
    found = []
    for part in re.split(r",|;|\band\b(?=.*\d ?%)", low):
        m = re.search(r"(\d{1,3}) ?(%|percent)", part) or re.search(r"\b(\d{1,2})\b", part)
        pct = 0 if remove else (int(m.group(1)) if m else None)
        has = lambda n: re.search(rf"(?<![\w-]){re.escape(n.rstrip('s'))}(?:e?s)?(?:'s)?(?![\w-])", part)
        top = [v for k, v in tops.items() if has(k)]
        sub = [v for k, v in subs.items() if has(k)]
        if sub:
            found += [(f"{top[0]} > {s}" if len(top) == 1 else s, pct) for s in sub]
        elif top:
            found += [(t, pct) for t in top]
        elif re.search(r"\b(all|every|everything)\b", part):
            found.append(("all", pct))
    return found
