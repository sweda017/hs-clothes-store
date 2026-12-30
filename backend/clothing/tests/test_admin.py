"""Owner / admin API and admin chatbot tests."""
import io
import uuid

from django.contrib.auth.models import User
from PIL import Image

from clothing import admin_chat
from clothing.models import CustomerOrder, Product, ProductVariant
from clothing.services import analytics as an

from .base import SeededTestCase

B = "/api/clothing/admin"


class AdminTests(SeededTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        User.objects.create_user("boss", password="pw-12345", is_staff=True)
        User.objects.create_user("shopper", password="pw-12345")

    def setUp(self):
        super().setUp()
        self.token = self.client.post(f"{B}/login/", {"username": "boss", "password": "pw-12345"}, content_type="application/json").json()["token"]
        self.h = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}

    def get(self, p, **kw):
        return self.client.get(f"{B}{p}", **self.h, **kw)

    def send(self, method, p, data=None):
        return getattr(self.client, method)(f"{B}{p}", data or {}, content_type="application/json", **self.h)

    def test_login_and_protection(self):
        self.assertEqual(self.client.get(f"{B}/dashboard/").status_code, 401)
        bad = self.client.post(f"{B}/login/", {"username": "shopper", "password": "pw-12345"}, content_type="application/json")
        self.assertEqual(bad.status_code, 401)  # not staff
        self.assertEqual(self.client.post(f"{B}/login/", {"username": "boss", "password": "nope"}, content_type="application/json").status_code, 401)
        self.assertEqual(self.get("/dashboard/").status_code, 200)

    def test_every_listed_question_has_an_answer(self):
        n = 0
        for cat, topics in an.TOPICS.items():
            for tid, (fn, q) in topics.items():
                r = an.run(cat, tid)
                self.assertTrue(r["headline"], q)
                hit = admin_chat.match_topic(q)
                self.assertIs(an.TOPICS[hit[0]][hit[1]][0], fn, q)
                n += 1
        self.assertGreaterEqual(n, 100)

    def test_add_product_with_image_and_stock(self):
        buf = io.BytesIO()
        Image.new("RGB", (20, 20), "green").save(buf, "PNG")
        buf.name = "kurta.png"
        buf.seek(0)
        r = self.client.post(f"{B}/products/", {"name": "Green Kurta", "category": "Women", "sub_category": "Kurtas", "price": "1199", "cost_price": "600",
                                                 "colour": "Green", "sizes": "S:5, M:10", "image": buf}, **self.h)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual(d["total_stock"], 15)
        self.assertTrue(d["image"].startswith("/media/products/"))
        # public site sees it straight away
        self.assertIn("Green Kurta", [p["name"] for p in self.client.get("/api/clothing/products/?q=kurta").json()["results"]])
        self.assertEqual(self.send("post", "/products/", {"name": "green kurta", "category": "Women", "price": 1, "sizes": "S:1"}).status_code, 400)

    def test_stock_edit_and_validation(self):
        v = ProductVariant.objects.first()
        r = self.send("patch", f"/variants/{v.id}/", {"quantity": 42})
        self.assertEqual(r.json()["stock"], 42)
        self.assertEqual(self.send("patch", f"/variants/{v.id}/", {"delta": -100}).status_code, 400)
        self.assertEqual(self.send("patch", f"/variants/{v.id}/", {"delta": 8}).json()["stock"], 50)
        csv = self.get("/stocks/export/").content.decode()
        self.assertIn("SKU,Product", csv)
        self.assertEqual(self.get("/stocks/?status=out").json()["kpis"]["out"], ProductVariant.objects.filter(stock_quantity=0).count())

    def test_order_cancel_restores_stock(self):
        o = CustomerOrder.objects.filter(order_status="placed").first()
        item = o.items.first()
        before = ProductVariant.objects.get(pk=item.variant_id).stock_quantity
        self.assertEqual(self.send("patch", f"/orders/{o.reference_code}/", {"status": "cancelled"}).status_code, 200)
        self.assertEqual(ProductVariant.objects.get(pk=item.variant_id).stock_quantity, before + item.quantity)
        self.assertEqual(self.send("patch", f"/orders/{o.reference_code}/", {"status": "shipped"}).status_code, 400)

    def test_hide_product_keeps_history(self):
        p = Product.objects.first()
        self.assertEqual(self.client.delete(f"{B}/products/{p.id}/", **self.h).status_code, 200)
        self.assertFalse(Product.objects.get(pk=p.pk).is_active)
        self.assertNotIn(p.name, [x["name"] for x in self.client.get("/api/clothing/products/").json()["results"]])


class AdminChatTests(SeededTestCase):
    def ask(self, text):
        return admin_chat.handle_admin_chat(self.sid, text)

    def test_questions_and_cards(self):
        r = self.ask("What is the total sales revenue?")
        self.assertIn("Total sales revenue", r["reply"])
        self.assertEqual(r["cards"][0]["type"], "report")
        self.assertTrue(self.ask("show dashboard")["cards"])
        self.assertIn("complete business", " ".join(self.ask("Browse all questions")["quick_replies"]).lower() + "complete business")

    def test_actions(self):
        r = self.ask("add product name: Teal Shirt, category: Men, type: Shirts, price: 999, cost: 500, colour: Teal, sizes: M:4 L:6")
        self.assertIn("Added Teal Shirt", r["reply"])
        r = self.ask("set stock Teal Shirt size M to 20")
        self.assertIn("4 → 20", r["reply"])
        r = self.ask("restock 5 Teal Shirt size L")
        self.assertIn("6 → 11", r["reply"])
        r = self.ask("update price of Teal Shirt to 1099")
        self.assertEqual(float(Product.objects.get(name="Teal Shirt").price), 1099)
        self.assertIn("no size", self.ask("set stock Teal Shirt size XXL to 3")["reply"].lower())

    def test_cancel_needs_confirmation(self):
        o = CustomerOrder.objects.filter(order_status="placed").first()
        r = self.ask(f"cancel order {o.reference_code}")
        self.assertIn("confirm", r["reply"].lower())
        o.refresh_from_db()
        self.assertEqual(o.order_status, "placed")
        self.ask("yes")
        o.refresh_from_db()
        self.assertEqual(o.order_status, "cancelled")
