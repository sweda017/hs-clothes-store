import uuid

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.serializers import ChatRequestSerializer
from core.utils import RateLimited

from . import chat, serializers as ser
from .models import BusinessFAQ, Conversation, CustomerOrder, HandoffRequest
from .services import cart as cart_svc
from .services import catalogue, faq, orders, returns, sizing
from .services.errors import ServiceError


def err(message, code="invalid", http=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message, "code": code}, status=http)


def session_of(request, source=None):
    raw = (source if source is not None else request.query_params).get("session_id")
    try:
        return uuid.UUID(str(raw))
    except (ValueError, TypeError, AttributeError):
        return None


class ServiceView(APIView):
    """Turn ServiceError into a clean 400 JSON response."""

    def handle_exception(self, exc):
        if isinstance(exc, ServiceError):
            http = status.HTTP_404_NOT_FOUND if exc.code == "not_found" else status.HTTP_400_BAD_REQUEST
            if exc.code == "verification_failed":
                http = status.HTTP_403_FORBIDDEN
            return err(exc.message, exc.code, http)
        return super().handle_exception(exc)


class ChatView(ServiceView):
    def post(self, request):
        s = ChatRequestSerializer(data=request.data)
        if not s.is_valid():
            return err("Please send a session_id and a message.")
        try:
            return Response(chat.handle_chat(s.validated_data["session_id"], s.validated_data["message"]))
        except RateLimited as e:
            return err(str(e), "rate_limited", status.HTTP_429_TOO_MANY_REQUESTS)
        except ValueError as e:
            return err(str(e))


class ChatHistoryView(ServiceView):
    def get(self, request):
        sid = session_of(request)
        if not sid:
            return err("A valid session_id is required.")
        return Response({"messages": chat.history(sid), "cart": ser.cart_dict(cart_svc.get_cart(sid))})

    def delete(self, request):
        sid = session_of(request)
        if not sid:
            return err("A valid session_id is required.")
        conv = Conversation.objects.filter(session_id=sid).first()
        if conv:
            conv.messages.all().delete()
            conv.state = {}
            conv.status = Conversation.Status.BOT
            conv.save(update_fields=["state", "status"])
        return Response({"ok": True, "message": "Chat history cleared."})


class InfoView(APIView):
    def get(self, request):
        return Response(ser.store_dict())


class CategoryView(APIView):
    def get(self, request):
        return Response(catalogue.category_tree())


def _float(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        raise ServiceError("Prices must be numbers.")


class ProductListView(ServiceView):
    def get(self, request):
        q = request.query_params
        in_stock = q.get("in_stock", "false").lower() == "true"
        raw_limit = int(q.get("limit", 0) or 0)
        limit = max(1, min(raw_limit, 100)) if raw_limit else None
        sort_by = q.get("sort_by", "")
        if sort_by not in ("", "price_asc", "price_desc", "newest"):
            raise ServiceError("Unsupported product sort order.")
        items = catalogue.search_products(
            query=q.get("q", ""), category=q.get("category", ""), colour=q.get("colour", ""),
            size=q.get("size", ""), min_price=_float(q.get("min_price")), max_price=_float(q.get("max_price")),
            in_stock_only=in_stock, limit=limit, sort_by=sort_by)
        return Response({"count": len(items), "results": [ser.product_dict(p) for p in items]})


class ProductDetailView(ServiceView):
    def get(self, request, pk):
        p = catalogue.find_product(pk)
        if not p:
            raise ServiceError("Product not found.", "not_found")
        return Response(ser.product_dict(p, detail=True))


class RecommendationsView(ServiceView):
    def get(self, request):
        pid = request.query_params.get("product_id")
        base = catalogue.find_product(pid) if pid else None
        items = catalogue.popular_products(4, exclude_id=base.id if base else None,
                                           category_top=base.category.top_level.name if base else None)
        return Response({"results": [ser.product_dict(p) for p in items]})


class SizeRecommendationView(ServiceView):
    def post(self, request):
        d = request.data
        r = sizing.recommend_size(d.get("category"), d.get("height_cm"), d.get("weight_kg"),
                                  d.get("chest_cm"), d.get("fit_preference") or d.get("fit"))
        pid = d.get("product_id")
        p = catalogue.find_product(pid) if pid else None
        if p:
            r["product_units"] = sizing.stock_for_size(p, r["size"], r["alt_size"])
        return Response(r)


class CartView(ServiceView):
    def get(self, request):
        sid = session_of(request)
        if not sid:
            return err("A valid session_id is required.")
        return Response(ser.cart_dict(cart_svc.get_cart(sid)))


class CartItemsView(ServiceView):
    def post(self, request):
        sid = session_of(request, request.data)
        if not sid:
            return err("A valid session_id is required.")
        variant_id = request.data.get("variant_id")
        if not variant_id and request.data.get("product_id"):
            p = catalogue.find_product(request.data["product_id"])
            v = cart_svc.resolve_variant(p, request.data.get("size", ""), request.data.get("colour")) if p else None
            variant_id = v.id if v else None
        if not variant_id:
            raise ServiceError("Please choose a valid product and size.")
        cart_svc.add_item(sid, variant_id, request.data.get("quantity", 1))
        return Response(ser.cart_dict(cart_svc.get_cart(sid)), status=status.HTTP_201_CREATED)


class CartItemDetailView(ServiceView):
    def patch(self, request, pk):
        sid = session_of(request, request.data)
        if not sid:
            return err("A valid session_id is required.")
        cart_svc.set_quantity(sid, pk, request.data.get("quantity"))
        return Response(ser.cart_dict(cart_svc.get_cart(sid)))

    def delete(self, request, pk):
        sid = session_of(request)
        if not sid:
            return err("A valid session_id is required.")
        cart_svc.remove_item(sid, pk)
        return Response(ser.cart_dict(cart_svc.get_cart(sid)))


class OrderCreateView(ServiceView):
    def post(self, request):
        sid = session_of(request, request.data)
        if not sid:
            return err("A valid session_id is required.")
        d = request.data
        order = orders.create_order(sid, d.get("name"), d.get("phone"), d.get("email"), d.get("address"))
        return Response(ser.order_dict(order), status=status.HTTP_201_CREATED)


class OrderDetailView(ServiceView):
    def get(self, request, code):
        contact = request.query_params.get("phone") or request.query_params.get("email") or ""
        return Response(ser.order_dict(orders.get_verified_order(code, contact)))


class ReturnCreateView(ServiceView):
    def post(self, request):
        d = request.data
        r = returns.create_return(d.get("reference_code"), d.get("phone") or d.get("email"),
                                  d.get("item"), d.get("request_type"), d.get("reason"))
        return Response(ser.return_dict(r), status=status.HTTP_201_CREATED)


class ReturnPolicyView(APIView):
    def get(self, request):
        return Response(returns.policy())


class FAQView(APIView):
    def get(self, request):
        return Response([{"id": f.id, "question": f.question, "answer": f.answer}
                         for f in BusinessFAQ.objects.filter(is_active=True)])


class HandoffView(ServiceView):
    def post(self, request):
        sid = session_of(request, request.data)
        conv = Conversation.objects.filter(session_id=sid).first() if sid else None
        h = HandoffRequest.objects.create(conversation=conv, reason=str(request.data.get("reason") or "Customer asked for staff")[:300])
        if conv:
            conv.status = Conversation.Status.HANDOFF
            conv.save(update_fields=["status"])
        return Response({"code": h.reference_code, "hours": faq.store_info()["hours"]}, status=status.HTTP_201_CREATED)
