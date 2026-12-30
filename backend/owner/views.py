import json, uuid
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse as J
from django.views.decorators.csrf import ensure_csrf_cookie
from clothing.models import Product, ProductVariant, ClothingCategory, Brand, Customer
from .models import Order, Item, Return, Review, Cost
from .bot import answer

@ensure_csrf_cookie
def session(request):
    if request.method == "POST":
        d = json.loads(request.body)
        if d.get("logout"): logout(request)
        else:
            u = authenticate(request, username=d.get("username"), password=d.get("password"))
            if not (u and u.is_staff): return J({"error": "Wrong login, or not a staff account."}, status=400)
            login(request, u)
    return J({"owner": request.user.is_staff})

def api(request, what):
    if not request.user.is_staff: return J({"error": "Please log in."}, status=403)
    d = json.loads(request.body) if request.method == "POST" else {}
    try:
        if what == "chat": return J({"reply": answer(d["message"])})
        if what == "product" and d:
            p = Product.objects.create(name=d["name"], price=float(d["price"]), colour_family=d["colour"],
                category=ClothingCategory.objects.get_or_create(name=d["category"])[0],
                brand=Brand.objects.get_or_create(name=d["brand"])[0])
            Cost.objects.create(product=p, price=float(d["cost"]))
            ProductVariant.objects.create(product=p, size=d["size"], colour=d["colour"], stock_quantity=int(d["stock"]), sku=d.get("sku") or uuid.uuid4().hex[:8].upper())
        if what == "order" and d:
            v = ProductVariant.objects.select_related("product__cost").get(sku__iexact=d["sku"])
            qty = int(d["qty"])
            if not 0 < qty <= v.stock_quantity: raise ValueError(f"Only {v.stock_quantity} in stock.")
            c = Customer.objects.get_or_create(phone=d["phone"], defaults={"name": d.get("name", "")})[0]
            o = Order.objects.create(customer=c, payment=d.get("payment") or "UPI", city=d.get("city", ""), age=d.get("age") or None,
                coupon=d.get("coupon", ""), campaign=d.get("campaign", ""), discount=float(d.get("discount") or 0))
            cost = getattr(v.product, "cost", None)
            Item.objects.create(order=o, variant=v, qty=qty, price=float(v.product.price), cost=float(cost.price) if cost else 0)
            v.stock_quantity -= qty; v.save()
        if what == "return" and d:
            i = Item.objects.filter(order_id=d["order"]).first()
            if not i: raise ValueError("Order not found.")
            Return.objects.create(item=i, reason=d["reason"], refund=float(d.get("refund") or 0), refunded=bool(d.get("refund")))
        if what == "review" and d:
            Review.objects.create(product=Product.objects.get(name__iexact=d["product"]), rating=min(5, max(1, int(d["rating"]))), comment=d.get("comment", ""))
    except Exception as e:
        return J({"error": f"Could not save: {e}"}, status=400)
    rows = ProductVariant.objects.select_related("product__category").order_by("product__name")
    return J({"stock": [{"sku": v.sku, "name": v.product.name, "category": v.product.category.name, "size": v.size, "colour": v.colour, "price": str(v.product.price), "qty": v.stock_quantity} for v in rows]})
