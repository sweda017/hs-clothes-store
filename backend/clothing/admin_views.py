"""Owner / admin API  (/api/clothing/admin/...). Sign in with a Django staff user; the token goes in the
Authorization header:  Bearer <token>."""
import csv
import uuid

from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.http import HttpResponse
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from core.utils import RateLimited

from django.http import HttpResponse
from .services import exports
from . import admin_chat
from .admin_tools import CATEGORY_LABEL
from .models import (BusinessFAQ, Campaign, ClothingCategory, CustomerOrder, HandoffRequest, Product, ProductVariant,
                     ReturnRequest)
from .serializers import image_url, money
from .services import admin_ops as ops
from .services import analytics as an
from .services.errors import ServiceError
from .views import err

SALT, MAX_AGE = "hs-admin", 12 * 3600


def make_token(user):
    return signing.dumps({"u": user.pk}, salt=SALT)


class AdminView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def initial(self, request, *a, **kw):
        header = request.headers.get("Authorization", "")
        token = header[7:] if header.startswith("Bearer ") else request.query_params.get("token", "")
        try:
            uid = signing.loads(token, salt=SALT, max_age=MAX_AGE)["u"]
            self.user = get_user_model().objects.get(pk=uid, is_active=True, is_staff=True)
        except Exception:
            raise AuthenticationFailed("Please sign in as admin.")
        super().initial(request, *a, **kw)

    def handle_exception(self, exc):
        if isinstance(exc, AuthenticationFailed):
            return err(str(exc.detail), "unauthorized", status.HTTP_401_UNAUTHORIZED)
        if isinstance(exc, ServiceError):
            return err(exc.message, exc.code, status.HTTP_404_NOT_FOUND if exc.code == "not_found" else status.HTTP_400_BAD_REQUEST)
        return super().handle_exception(exc)


class LoginView(APIView):
    def post(self, request):
        user = authenticate(username=(request.data.get("username") or "").strip(), password=request.data.get("password") or "")
        if not user or not user.is_staff:
            return err("Wrong username or password.", "bad_login", status.HTTP_401_UNAUTHORIZED)
        return Response({"token": make_token(user), "username": user.username})


class MeView(AdminView):
    def get(self, request):
        return Response({"username": self.user.username})


class FactsView(AdminView):
    """One row per sold line, so the dashboard can cross-filter in the browser."""
    def get(self, request):
        return Response([{"order": l.o.reference_code, "date": l.day.isoformat(), "month": f"{l.day:%Y-%m}", "category": l.cat,
                          "type": f"{l.cat} {l.sub}", "product": l.p.name, "size": l.size, "payment": l.o.payment_method.upper(),
                          "qty": l.qty, "revenue": round(l.rev, 2), "cost": round(l.cost, 2)} for l in an.Biz().L])


class ExportView(AdminView):
    def get(self, request, dataset, fmt):
        if dataset not in exports.DATASETS or fmt not in exports.FORMATS:
            return Response({"error": "Unknown download."}, status=404)
        r = HttpResponse(exports.build(dataset, fmt), content_type=exports.TYPES[fmt])
        r["Content-Disposition"] = f'attachment; filename="hs-{dataset}.{fmt}"'
        return r


class DashboardView(AdminView):
    def get(self, request):
        return Response(an.dashboard())


def product_admin_dict(p):
    vs = list(p.variants.all())
    return {"id": p.id, "name": p.name, "category": p.category.top_level.name, "sub_category": p.category.name, "brand": p.brand.name,
            "price": money(p.price), "cost_price": money(p.cost_price), "discount_percent": p.discount_percent, "sale_price": money(p.sale_price), "colour": p.colour_family, "badge": p.badge, "description": p.description,
            "is_active": p.is_active, "image": image_url(p.image), "total_stock": sum(v.stock_quantity for v in vs),
            "variants": [{"id": v.id, "size": v.size, "colour": v.colour, "stock": v.stock_quantity, "sku": v.sku} for v in vs]}


def _products():
    return Product.objects.select_related("category__parent", "brand").prefetch_related("variants").order_by("id")


class ProductsView(AdminView):
    def get(self, request):
        q = request.query_params.get("q", "").lower()
        items = [product_admin_dict(p) for p in _products() if q in p.name.lower() or q in p.category.name.lower() or q in p.category.parent.name.lower()]
        return Response({"results": items, "categories": {c.name: [x.name for x in c.children.all()] for c in ClothingCategory.objects.filter(parent=None).prefetch_related("children")}})

    def post(self, request):
        d = request.data
        p = ops.create_product(d.get("name"), d.get("category"), d.get("sub_category"), d.get("price"), d.get("cost_price") or 0, d.get("colour"),
                               d.get("sizes"), d.get("brand") or "HS Originals", d.get("description", ""), d.get("badge", ""), request.FILES.get("image"))
        return Response(product_admin_dict(_products().get(pk=p.pk)), status=status.HTTP_201_CREATED)


class ProductDetailView(AdminView):
    def patch(self, request, pk):
        p = ops.find_product(pk)
        d = request.data
        active = d.get("is_active")
        if isinstance(active, str):
            active = active.lower() in ("1", "true", "yes", "on")
        ops.update_product(p, name=d.get("name"), description=d.get("description"), badge=d.get("badge"), price=d.get("price"), cost_price=d.get("cost_price"),
                           colour_family=d.get("colour"), is_active=active, category=d.get("category"), sub_category=d.get("sub_category"), brand=d.get("brand"),
                           image=request.FILES.get("image"))
        return Response(product_admin_dict(_products().get(pk=p.pk)))

    def delete(self, request, pk):  # hide, never lose sales history
        ops.update_product(ops.find_product(pk), is_active=False)
        return Response({"ok": True})


class VariantsView(AdminView):
    def post(self, request, pk):
        p = ops.find_product(pk)
        v = ops.add_variant(p, request.data.get("size"), request.data.get("quantity") or 0, request.data.get("colour"))
        return Response({"id": v.id, "size": v.size, "stock": v.stock_quantity, "sku": v.sku}, status=status.HTTP_201_CREATED)


class VariantDetailView(AdminView):
    def patch(self, request, pk):
        v = ProductVariant.objects.select_related("product").filter(pk=pk).first()
        if not v:
            raise ServiceError("Variant not found.", "not_found")
        d = request.data
        if d.get("quantity") is not None:
            ops.set_stock(v, quantity=d["quantity"])
        else:
            ops.set_stock(v, delta=d.get("delta") or 0)
        return Response({"id": v.id, "stock": v.stock_quantity})


def _stock_rows(request):
    q, st = request.query_params.get("q", "").lower(), request.query_params.get("status", "all")
    rows = []
    for v in ProductVariant.objects.select_related("product__category__parent").order_by("product__name", "id"):
        s = "out" if v.stock_quantity == 0 else "low" if v.stock_quantity <= an.LOW else "in"
        if (q in v.sku.lower() or q in v.product.name.lower()) and st in ("all", s):
            rows.append({"id": v.id, "sku": v.sku, "product": v.product.name, "product_id": v.product_id, "category": v.product.category.top_level.name, "size": v.size,
                         "colour": v.colour, "price": money(v.product.price), "stock": v.stock_quantity, "status": s, "hidden": not v.product.is_active})
    return rows


class StocksView(AdminView):
    def get(self, request):
        rows = _stock_rows(request)
        allv = ProductVariant.objects.all()
        return Response({"results": rows, "kpis": {"skus": allv.count(), "units": sum(v.stock_quantity for v in allv),
                                                    "low": len([v for v in allv if 0 < v.stock_quantity <= an.LOW]), "out": allv.filter(stock_quantity=0).count()}})


class StocksExportView(AdminView):
    def get(self, request):
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = "attachment; filename=hs-stock.csv"
        w = csv.writer(resp)
        w.writerow(["SKU", "Product", "Category", "Size", "Colour", "Price", "Stock", "Status"])
        for r in _stock_rows(request):
            w.writerow([r["sku"], r["product"], r["category"], r["size"], r["colour"], r["price"], r["stock"], r["status"]])
        return resp


def order_admin_dict(o):
    return {"code": o.reference_code, "customer": o.customer.name, "phone": o.customer.phone, "status": o.order_status, "status_label": o.get_order_status_display(),
            "total": money(o.total_amount), "tracking": o.tracking_number, "address": o.delivery_address, "payment": o.get_payment_method_display(),
            "placed": o.created_at.strftime("%d %b %Y"), "items": [f"{i.quantity} × {i.variant.product.name} ({i.variant.size})" for i in o.items.all()]}


class OrdersView(AdminView):
    def get(self, request):
        st, q = request.query_params.get("status", "all"), request.query_params.get("q", "").lower()
        qs = CustomerOrder.objects.select_related("customer").prefetch_related("items__variant__product")
        if st != "all":
            qs = qs.filter(order_status=st)
        res = [order_admin_dict(o) for o in qs[:300] if q in o.reference_code.lower() or q in o.customer.name.lower() or q in o.customer.phone]
        return Response({"results": res})


class OrderDetailView(AdminView):
    def patch(self, request, code):
        o = CustomerOrder.objects.filter(reference_code=code.upper()).first()
        if not o:
            raise ServiceError("Order not found.", "not_found")
        ops.set_order_status(o, request.data.get("status"))
        return Response(order_admin_dict(CustomerOrder.objects.prefetch_related("items__variant__product").get(pk=o.pk)))


def return_admin_dict(r):
    return {"code": r.reference_code, "order": r.order.reference_code, "type": r.request_type, "item": r.order_item.variant.product.name, "size": r.order_item.variant.size,
            "reason": r.reason, "status": r.status, "status_label": r.get_status_display(), "amount": money(r.order_item.unit_price * r.order_item.quantity),
            "date": r.created_at.strftime("%d %b %Y")}


class ReturnsView(AdminView):
    def get(self, request):
        return Response({"results": [return_admin_dict(r) for r in ReturnRequest.objects.select_related("order", "order_item__variant__product")]})


class ReturnDetailView(AdminView):
    def patch(self, request, code):
        r = ReturnRequest.objects.filter(reference_code=code.upper()).first()
        if not r:
            raise ServiceError("Return request not found.", "not_found")
        return Response(return_admin_dict(ops.set_return_status(r, request.data.get("status"))))


class FAQsView(AdminView):
    def get(self, request):
        return Response({"results": [{"id": f.id, "question": f.question, "answer": f.answer} for f in BusinessFAQ.objects.all()]})

    def post(self, request):
        f = ops.save_faq(request.data.get("question"), request.data.get("answer"))
        return Response({"id": f.id, "question": f.question, "answer": f.answer}, status=status.HTTP_201_CREATED)


class FAQDetailView(AdminView):
    def patch(self, request, pk):
        f = BusinessFAQ.objects.filter(pk=pk).first()
        if not f:
            raise ServiceError("FAQ not found.", "not_found")
        ops.save_faq(request.data.get("question", f.question), request.data.get("answer", f.answer), f)
        return Response({"id": f.id, "question": f.question, "answer": f.answer})

    def delete(self, request, pk):
        BusinessFAQ.objects.filter(pk=pk).delete()
        return Response({"ok": True})


class HandoffsView(AdminView):
    def get(self, request):
        return Response({"results": [{"id": h.id, "code": h.reference_code, "reason": h.reason, "status": h.status, "date": h.created_at.strftime("%d %b %Y %H:%M")} for h in HandoffRequest.objects.all()[:50]]})

    def patch(self, request, pk=None):
        HandoffRequest.objects.filter(pk=pk).update(status="resolved")
        return Response({"ok": True})


class CampaignsView(AdminView):
    def get(self, request):
        return Response({"results": [{"id": c.id, "code": c.code, "name": c.name, "percent": c.discount_percent, "active": c.is_active,
                                      "orders": c.orders.exclude(order_status="cancelled").count()} for c in Campaign.objects.all()]})

    def post(self, request):
        d = request.data
        c = ops.save_campaign(d.get("code"), d.get("name"), d.get("percent"), d.get("active", True))
        return Response({"id": c.id, "code": c.code}, status=status.HTTP_201_CREATED)


class CampaignDetailView(AdminView):
    def patch(self, request, pk):
        c = Campaign.objects.filter(pk=pk).first()
        if not c:
            raise ServiceError("Campaign not found.", "not_found")
        c.is_active = bool(request.data.get("active"))
        c.save(update_fields=["is_active"])
        return Response({"ok": True})


class QuestionsView(AdminView):
    def get(self, request):
        return Response({"categories": [{"key": k, "label": CATEGORY_LABEL[k], "questions": [q for _, q in t.values()]} for k, t in an.TOPICS.items()]})


def _sid(src):
    try:
        return uuid.UUID(str(src.get("session_id")))
    except (ValueError, TypeError):
        return None


class AdminChatView(AdminView):
    def post(self, request):
        sid = _sid(request.data)
        if not sid or not str(request.data.get("message", "")).strip():
            return err("Please send a session_id and a message.")
        try:
            return Response(admin_chat.handle_admin_chat(sid, request.data["message"]))
        except RateLimited as e:
            return err(str(e), "rate_limited", status.HTTP_429_TOO_MANY_REQUESTS)
        except ValueError as e:
            return err(str(e))


class AdminChatHistoryView(AdminView):
    def get(self, request):
        sid = _sid(request.query_params)
        return Response({"messages": admin_chat.admin_history(sid) if sid else []})

    def delete(self, request):
        from .models import Conversation
        sid = _sid(request.query_params)
        conv = Conversation.objects.filter(session_id=sid).first() if sid else None
        if conv and conv.state.get("admin"):
            conv.messages.all().delete()
            conv.state = {"admin": True}
            conv.save(update_fields=["state"])
        return Response({"ok": True})
