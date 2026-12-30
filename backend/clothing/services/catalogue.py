"""Product search & filtering. All prices/stock come from the database."""
import difflib
import re
from decimal import Decimal

from django.db.models import Prefetch, Q

from ..constants import CATEGORY_ALIASES, COLOUR_GROUPS
from ..models import ClothingCategory, Product, ProductVariant

STOP_WORDS = {
    "a", "an", "the", "i", "me", "my", "we", "you", "want", "need", "looking", "look", "for",
    "show", "find", "get", "give", "some", "any", "please", "pls", "in", "on", "of", "to", "with",
    "and", "or", "is", "are", "do", "have", "has", "can", "could", "would", "like", "buy", "see",
    "under", "below", "above", "over", "less", "than", "more", "upto", "up", "within", "around",
    "about", "rs", "inr", "rupees", "size", "colour", "color", "price", "budget", "available",
    "wear", "wearing", "something", "stuff", "items", "item", "clothes", "clothing", "wears",
    "your", "store", "what", "which", "any", "do", "does", "got", "new", "latest", "options",
    "product", "products", "all", "available", "cheapest", "cheap", "lowest", "price", "prices",
    "expensive", "highest", "sort", "from", "to", "first", "top", "best",
}

SYNONYMS = {
    "tee": "t-shirt", "tees": "t-shirt", "tshirt": "t-shirt", "tshirts": "t-shirt",
    "t-shirts": "t-shirt", "jean": "jeans", "frock": "dress", "frocks": "dress", "gown": "dress",
    "kurti": "kurta", "kurtis": "kurta", "kurtas": "kurta", "pant": "chinos", "pants": "chinos",
    "trouser": "chinos", "trousers": "chinos", "dungarees": "dungaree", "overalls": "dungaree",
    "shirts": "shirt", "dresses": "dress", "skirts": "skirt", "top": "t-shirt", "tops": "t-shirt",
}

SIZE_ALIASES = {"small": "S", "medium": "M", "large": "L", "extra large": "XL", "xlarge": "XL"}


def normalise_category(text):
    """'men's' -> 'Men'; 'dresses' stays 'dresses' (matched against sub-categories)."""
    t = (text or "").strip().lower()
    return CATEGORY_ALIASES.get(t, (text or "").strip())


def normalise_size(text):
    t = (text or "").strip()
    if not t:
        return ""
    return SIZE_ALIASES.get(t.lower(), t.upper())


def colour_names(text):
    t = (text or "").strip().lower()
    return COLOUR_GROUPS.get(t, [t] if t else [])


def active_products():
    variants = Prefetch("variants", queryset=ProductVariant.objects.order_by("id"))
    return (
        Product.objects.filter(is_active=True)
        .select_related("category", "category__parent", "brand")
        .prefetch_related(variants)
    )


def _vocabulary():
    words = set()
    for p in active_products():
        blob = f"{p.name} {p.category.name} {p.category.parent.name if p.category.parent else ''}"
        words.update(re.findall(r"[a-z\-]+", blob.lower()))
    return words


def _haystack(p):
    parent = p.category.parent.name if p.category.parent else ""
    return " ".join([p.name, p.description, p.category.name, parent, p.colour_family, p.brand.name]).lower()


def _token_matches(token, hay, vocab):
    token = SYNONYMS.get(token, token)
    if token in hay:
        return True
    if token.endswith("s") and token[:-1] in hay:
        return True
    close = difflib.get_close_matches(token, vocab, n=1, cutoff=0.78)  # tolerate typos
    return bool(close and close[0] in hay)


def search_products(query="", category="", colour="", size="", min_price=None,
                    max_price=None, in_stock_only=True, limit=5, sort_by=""):
    """Search active products with optional price ordering; all filters use live DB values."""
    qs = active_products()
    category = normalise_category(category)
    if category:
        qs = qs.filter(
            Q(category__name__iexact=category) | Q(category__parent__name__iexact=category)
            | Q(category__name__icontains=category.rstrip("s"))
        )
    if min_price not in (None, ""):
        qs = qs.filter(price__gte=Decimal(str(min_price)))
    if max_price not in (None, ""):
        qs = qs.filter(price__lte=Decimal(str(max_price)))

    products = list(qs)
    if colour:
        wanted = colour_names(colour)
        products = [
            p for p in products
            if p.colour_family.lower() in wanted or any(v.colour.lower() in wanted for v in p.variants.all())
        ]
    if size:
        sz = normalise_size(size)
        products = [p for p in products if any(v.size.upper() == sz and v.stock_quantity > 0 for v in p.variants.all())]
    if in_stock_only:
        products = [p for p in products if any(v.stock_quantity > 0 for v in p.variants.all())]

    tokens = [t for t in re.findall(r"[a-z0-9\-']+", (query or "").lower()) if t not in STOP_WORDS]
    tokens = [t.replace("'s", "") for t in tokens]
    tokens = [t for t in tokens if t not in CATEGORY_ALIASES and t not in COLOUR_GROUPS and len(t) > 1]
    if tokens:
        vocab = _vocabulary()
        products = [p for p in products if all(_token_matches(t, _haystack(p), vocab) for t in tokens)]
    if sort_by == "price_asc":
        products.sort(key=lambda p: (p.price, p.id))
    elif sort_by == "price_desc":
        products.sort(key=lambda p: (-p.price, p.id))
    elif sort_by == "newest":
        products.sort(key=lambda p: (p.created_at, p.id), reverse=True)
    return products[: int(limit)] if limit else products


def popular_products(limit=4, exclude_id=None, category_top=None):
    qs = active_products()
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    items = [p for p in qs if any(v.stock_quantity > 0 for v in p.variants.all())]
    if category_top:
        same = [p for p in items if p.category.top_level.name == category_top]
        items = same + [p for p in items if p not in same]
    # products flagged with a badge (e.g. Bestseller) first
    items.sort(key=lambda p: (not p.badge, p.id))
    return items[:limit]


def find_product(product_id=None, name=None):
    """Resolve a product from an id or a (possibly misspelt) name."""
    if product_id not in (None, ""):
        try:
            return active_products().filter(id=int(product_id)).first()
        except (TypeError, ValueError):
            return None
    if name:
        hits = search_products(query=name, in_stock_only=False, limit=1)
        return hits[0] if hits else None
    return None


def category_tree():
    tops = ClothingCategory.objects.filter(parent__isnull=True).prefetch_related("children")
    return [
        {"id": c.id, "name": c.name, "description": c.description,
         "children": [{"id": ch.id, "name": ch.name} for ch in c.children.all()]}
        for c in tops
    ]
