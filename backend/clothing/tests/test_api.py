"""API tests: every endpoint with valid and invalid input."""
import uuid

from .base import SeededTestCase

BASE = "/api/clothing"


class ApiTests(SeededTestCase):
    def post(self, path, data):
        return self.client.post(f"{BASE}{path}", data, content_type="application/json")

    def test_reference_endpoints(self):
        self.assertEqual(self.client.get(f"{BASE}/info/").json()["city"], "Chennai")
        tree = self.client.get(f"{BASE}/categories/").json()
        self.assertEqual({c["name"] for c in tree}, {"Women", "Men", "Kids"})
        self.assertGreaterEqual(len(self.client.get(f"{BASE}/faqs/").json()), 5)
        self.assertEqual(self.client.get(f"{BASE}/policies/returns/").json()["window_days"], 14)

    def test_product_filters(self):
        r = self.client.get(f"{BASE}/products/?q=dress&category=Women&colour=black&max_price=1500").json()
        self.assertEqual([p["name"] for p in r["results"]], ["Black Casual Dress"])
        self.assertTrue(r["results"][0]["image"].startswith("/media/products/"))
        self.assertEqual(self.client.get(f"{BASE}/products/?max_price=abc").status_code, 400)

    def test_product_detail_and_404(self):
        pid = self.client.get(f"{BASE}/products/?q=dress").json()["results"][0]["id"]
        d = self.client.get(f"{BASE}/products/{pid}/").json()
        self.assertTrue(d["size_chart"] and d["variants"])
        self.assertEqual(self.client.get(f"{BASE}/products/99999/").status_code, 404)
        self.assertTrue(self.client.get(f"{BASE}/products/recommendations/?product_id={pid}").json()["results"])

    def test_size_recommendation(self):
        r = self.post("/size-recommendation/", {"category": "Women", "height_cm": 165, "weight_kg": 58, "fit_preference": "regular"})
        self.assertEqual(r.json()["size"], "M")
        self.assertEqual(self.post("/size-recommendation/", {"category": "Women", "height_cm": "x", "weight_kg": 58}).status_code, 400)

    def test_cart_lifecycle_and_order(self):
        sid = str(self.sid)
        pid = self.client.get(f"{BASE}/products/?q=dress&category=Women").json()["results"][0]["id"]
        r = self.post("/cart/items/", {"session_id": sid, "product_id": pid, "size": "M", "quantity": 2})
        self.assertEqual(r.status_code, 201)
        item = r.json()["items"][0]
        r = self.client.patch(f"{BASE}/cart/items/{item['id']}/", {"session_id": sid, "quantity": 3}, content_type="application/json")
        self.assertEqual(r.json()["total"], 999 * 3)
        self.assertEqual(self.post("/cart/items/", {"session_id": sid, "product_id": pid, "size": "XXL"}).status_code, 400)
        self.assertEqual(self.client.get(f"{BASE}/cart/").status_code, 400)  # no session id
        o = self.post("/orders/", {"session_id": sid, "name": "Meena R", "phone": "9840011111", "address": "5 Cathedral Road, Chennai 600086"})
        self.assertEqual(o.status_code, 201)
        code = o.json()["reference_code"]
        self.assertEqual(self.client.get(f"{BASE}/orders/{code}/?phone=9840011111").json()["status"], "placed")
        self.assertEqual(self.client.get(f"{BASE}/orders/{code}/?phone=9999999999").status_code, 403)
        self.assertEqual(self.client.get(f"{BASE}/orders/{code}/").status_code, 403)
        self.assertEqual(self.client.get(f"{BASE}/cart/?session_id={sid}").json()["count"], 0)

    def test_delete_item(self):
        sid = str(self.sid)
        pid = self.client.get(f"{BASE}/products/?q=dress&category=Women").json()["results"][0]["id"]
        item = self.post("/cart/items/", {"session_id": sid, "product_id": pid, "size": "M"}).json()["items"][0]
        r = self.client.delete(f"{BASE}/cart/items/{item['id']}/?session_id={sid}")
        self.assertEqual(r.json()["count"], 0)
        self.assertEqual(self.client.delete(f"{BASE}/cart/items/{item['id']}/?session_id={sid}").status_code, 404)

    def test_returns_and_handoff(self):
        ok = self.post("/returns/", {"reference_code": "HS-7310", "phone": "9876543210", "item": "Crimson Linen Kurta", "request_type": "exchange", "reason": "Need size L"})
        self.assertEqual(ok.status_code, 201)
        bad = self.post("/returns/", {"reference_code": "HS-7310", "phone": "1111111111", "item": "x", "request_type": "return", "reason": "abc"})
        self.assertEqual(bad.status_code, 403)
        h = self.post("/handoff/", {"session_id": str(self.sid), "reason": "Need help"})
        self.assertTrue(h.json()["code"].startswith("HR-"))

    def test_chat_validation(self):
        self.assertEqual(self.post("/chat/", {"message": "hi"}).status_code, 400)
        self.assertEqual(self.post("/chat/", {"session_id": str(self.sid), "message": "  "}).status_code, 400)
        self.assertEqual(self.post("/chat/", {"session_id": str(self.sid), "message": "x" * 501}).status_code, 400)
        self.assertEqual(self.client.get(f"{BASE}/chat/history/?session_id=bad").status_code, 400)


    def test_clear_chat_history_preserves_cart(self):
        sid = str(self.sid)
        self.post("/chat/", {"session_id": sid, "message": "hi"})
        pid = self.client.get(f"{BASE}/products/?q=dress&category=Women").json()["results"][0]["id"]
        self.post("/cart/items/", {"session_id": sid, "product_id": pid, "size": "M"})
        cleared = self.client.delete(f"{BASE}/chat/history/?session_id={sid}")
        self.assertEqual(cleared.status_code, 200)
        history = self.client.get(f"{BASE}/chat/history/?session_id={sid}").json()
        self.assertEqual(history["messages"], [])
        self.assertEqual(history["cart"]["count"], 1)

    def test_chat_rate_limit(self):
        from django.core.cache import cache
        cache.clear()
        codes = [self.post("/chat/", {"session_id": str(self.sid), "message": "hi"}).status_code for _ in range(23)]
        self.assertEqual(codes.count(429), 3)
        cache.clear()

    def test_chat_history_persists(self):
        self.post("/chat/", {"session_id": str(self.sid), "message": "show women's dresses"})
        h = self.client.get(f"{BASE}/chat/history/?session_id={self.sid}").json()
        self.assertEqual([m["sender"] for m in h["messages"]], ["user", "bot"])
        self.assertEqual(h["messages"][1]["cards"][0]["type"], "products")
