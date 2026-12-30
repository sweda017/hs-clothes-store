"""Size recommendation from the SizeChart table (no AI guessing)."""
from ..models import ClothingCategory, SizeChart
from .catalogue import normalise_category
from .errors import ServiceError

FITS = ("slim", "regular", "relaxed")


def top_category(name):
    name = normalise_category(name)
    cat = ClothingCategory.objects.filter(name__iexact=name).first()
    if not cat:
        raise ServiceError("Please tell me if the size is for Men, Women or Kids.", "category_required")
    return cat.top_level


def _dev(value, low, high):
    return 0 if low <= value <= high else min(abs(value - low), abs(value - high))


def _num(v, label, lo, hi):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ServiceError(f"Please share your {label} as a number.", "invalid")
    if not lo <= v <= hi:
        raise ServiceError(f"That {label} doesn't look right (expected {lo}–{hi}).", "invalid")
    return v


def recommend_size(category, height_cm, weight_kg, chest_cm=None, fit="regular"):
    top = top_category(category)
    kids = top.name == "Kids"
    height = _num(height_cm, "height in cm", 70 if kids else 120, 160 if kids else 230)
    weight = _num(weight_kg, "weight in kg", 8 if kids else 25, 60 if kids else 250)
    chest = _num(chest_cm, "chest in cm", 40, 160) if chest_cm not in (None, "") else None
    fit = (fit or "regular").lower()
    if fit not in FITS:
        fit = "regular"

    rows = list(SizeChart.objects.filter(category=top).order_by("display_order"))
    if not rows:
        raise ServiceError("Size chart is not available for this category yet.", "no_chart")

    def score(r):
        h = _dev(height, r.height_min_cm, r.height_max_cm) * (2.0 if kids else 1.0)
        w = _dev(weight, r.weight_min_kg, r.weight_max_kg) * (1.0 if kids else 1.5)
        c = _dev(chest, r.chest_min_cm, r.chest_max_cm) * 2.0 if chest is not None else 0
        return h + w + c

    scored = sorted(range(len(rows)), key=lambda i: (score(rows[i]), i))
    idx = scored[0]
    note = "Based on your height and weight"
    note += " and chest measurement." if chest is not None else "."
    if fit == "relaxed" and idx + 1 < len(rows):
        idx += 1
        note += " Sized up one for a relaxed fit."
    elif fit == "slim":
        note += " Slim fits sit close to the body – size up if you prefer more room."
    row = rows[idx]
    return {
        "category": top.name, "size": row.size, "alt_size": row.alt_size, "fit": fit,
        "height_cm": height, "weight_kg": weight, "note": note,
        "chart_row": chart_row(row),
    }


def chart_row(r):
    return {
        "size": r.size, "alt_size": r.alt_size,
        "chest": f"{r.chest_min_cm}–{r.chest_max_cm}", "waist": f"{r.waist_min_cm}–{r.waist_max_cm}",
        "hip": f"{r.hip_min_cm}–{r.hip_max_cm}", "height": f"{r.height_min_cm}–{r.height_max_cm} cm",
    }


def size_chart(category_top):
    return [chart_row(r) for r in SizeChart.objects.filter(category=category_top).order_by("display_order")]


def stock_for_size(product, size, alt_size=""):
    """Units in stock for a recommended size (matches either letter or waist/age size)."""
    wanted = {size.upper(), (alt_size or "").upper()} - {""}
    return sum(v.stock_quantity for v in product.variants.all() if v.size.upper() in wanted)
