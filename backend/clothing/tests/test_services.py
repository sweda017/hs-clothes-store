"""Unit tests for the services layer: stock, cart, totals, size logic, privacy, returns."""
from datetime import timedelta

from django.utils import timezone

from clothing.models import CustomerOrder, OrderItem, Product, ProductVariant
from clothing.services import cart, catalogue, orders, returns, sizing
from clothing.services.errors import ServiceError

from .base import SeededTestCase


def variant(name, size):
    return ProductVariant.objects.get(product__name=name, size=size)


class CatalogueTests(SeededTestCase):
    def test_black_dress_under_1500(self):
        r = catalogue.search_products(query="dress", category="Women", colour="black", max_price=1500)
        self.assertEqual([p.name for p in r], ["Black Casual Dress"])

    def test_category_and_alias(self):
        names = {p.name for p in catalogue.search_products(category="men's", query="jeans")}
        self.assertEqual(names, {"Blue Denim Jeans"})

    def test_colour_group_blue_matches_indigo(self):
        self.assertTrue(catalogue.search_products(colour="blue", category="Men"))

    def test_misspelling_tolerated(self):
        self.assertEqual(catalogue.search_products(query="jeens")[0].name, "Blue Denim Jeans")

    def test_size_filter_only_in_stock(self):
        names = {p.name for p in catalogue.search_products(size="36", category="Men")}
        self.assertNotIn("Blue Denim Jeans", names)  # size 36 jeans is out of stock
        self.assertIn("Beige Slim Chinos", names)

    def test_out_of_stock_hidden_but_findable(self):
        self.assertTrue(catalogue.search_products(query="maxi"))            # other sizes are in stock
        self.assertEqual(catalogue.search_products(size="XL", query="maxi"), [])  # XL is sold out

    def test_empty_catalogue(self):
        OrderItem.objects.all().delete()
        Product.objects.all().delete()
        self.assertEqual(catalogue.search_products(query="dress"), [])
        self.assertEqual(catalogue.popular_products(), [])


class CartTests(SeededTestCase):
    def test_add_merge_and_total(self):
        v = variant("Black Casual Dress", "M")
        cart.add_item(self.sid, v.id, 1)
        cart.add_item(self.sid, v.id, 2)
        c = cart.get_cart(self.sid)
        self.assertEqual(c.items.get().quantity, 3)
        self.assertEqual(cart.cart_total(c), 999 * 3)

    def test_cannot_exceed_stock(self):
        v = variant("Black Casual Dress", "XL")  # stock 3
        with self.assertRaises(ServiceError) as ctx:
            cart.add_item(self.sid, v.id, 4)
        self.assertEqual(ctx.exception.code, "insufficient_stock")

    def test_out_of_stock_rejected(self):
        with self.assertRaises(ServiceError) as ctx:
            cart.add_item(self.sid, variant("Blue Denim Jeans", "36").id, 1)
        self.assertEqual(ctx.exception.code, "out_of_stock")

    def test_bad_quantity(self):
        with self.assertRaises(ServiceError):
            cart.add_item(self.sid, variant("Black Casual Dress", "M").id, 0)
        with self.assertRaises(ServiceError):
            cart.add_item(self.sid, variant("Black Casual Dress", "M").id, "abc")

    def test_set_quantity_and_remove(self):
        item = cart.add_item(self.sid, variant("Black Casual Dress", "M").id, 1)
        cart.set_quantity(self.sid, item.id, 2)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)
        cart.set_quantity(self.sid, item.id, 0)
        self.assertEqual(cart.get_cart(self.sid).items.count(), 0)

    def test_carts_are_isolated_per_session(self):
        import uuid
        cart.add_item(self.sid, variant("Black Casual Dress", "M").id, 1)
        self.assertEqual(cart.get_cart(uuid.uuid4()).items.count(), 0)


class SizingTests(SeededTestCase):
    def test_women_165_58_is_m(self):
        self.assertEqual(sizing.recommend_size("Women", 165, 58)["size"], "M")

    def test_relaxed_sizes_up(self):
        self.assertEqual(sizing.recommend_size("Women", 165, 58, fit="relaxed")["size"], "L")

    def test_men_returns_waist_size(self):
        r = sizing.recommend_size("Men", 172, 70)
        self.assertEqual((r["size"], r["alt_size"]), ("M", "32"))

    def test_kids_by_height(self):
        self.assertEqual(sizing.recommend_size("Kids", 115, 20)["size"], "6Y")

    def test_chest_changes_result(self):
        self.assertEqual(sizing.recommend_size("Women", 165, 58, chest_cm=100)["size"], "L")

    def test_invalid_numbers(self):
        for bad in (("Women", "tall", 60), ("Women", 165, -5), ("Women", 400, 60)):
            with self.assertRaises(ServiceError):
                sizing.recommend_size(*bad)

    def test_unknown_category(self):
        with self.assertRaises(ServiceError):
            sizing.recommend_size("Pets", 165, 58)


class OrderTests(SeededTestCase):
    def _order(self, size="M", qty=2, **kw):
        v = variant("Black Casual Dress", size)
        cart.add_item(self.sid, v.id, qty)
        args = dict(name="Ravi Kumar", phone="98400 12345", email="", address="12 Anna Salai, Chennai 600002")
        args.update(kw)
        return orders.create_order(self.sid, **args)

    def test_order_totals_stock_and_price_snapshot(self):
        before = variant("Black Casual Dress", "M").stock_quantity
        o = self._order()
        self.assertEqual(o.total_amount, 1998)
        self.assertEqual(variant("Black Casual Dress", "M").stock_quantity, before - 2)
        p = Product.objects.get(name="Black Casual Dress")
        p.price = 1200
        p.save()
        self.assertEqual(o.items.get().unit_price, 999)  # later price change doesn't alter old orders
        self.assertEqual(cart.get_cart(self.sid).items.count(), 0)  # new empty cart

    def test_empty_cart(self):
        with self.assertRaises(ServiceError) as ctx:
            orders.create_order(self.sid, "Ravi", "9840012345", "", "12 Anna Salai, Chennai")
        self.assertEqual(ctx.exception.code, "empty_cart")

    def test_validation(self):
        for kw in ({"phone": "123"}, {"name": ""}, {"address": "x"}, {"email": "nope"}):
            with self.assertRaises(ServiceError):
                self._order(**kw)

    def test_stock_rechecked_at_purchase(self):
        v = variant("Black Casual Dress", "XL")
        cart.add_item(self.sid, v.id, 3)
        ProductVariant.objects.filter(pk=v.pk).update(stock_quantity=1)  # sold elsewhere meanwhile
        with self.assertRaises(ServiceError):
            orders.create_order(self.sid, "Ravi Kumar", "9840012345", "", "12 Anna Salai, Chennai")

    def test_tracking_privacy(self):
        o = self._order()
        self.assertEqual(orders.get_verified_order(o.reference_code, "9840012345").pk, o.pk)
        self.assertEqual(orders.get_verified_order(o.reference_code.lower(), "+91 98400 12345").pk, o.pk)
        for wrong in ("9876543210", "", "someone@x.com"):
            with self.assertRaises(ServiceError) as ctx:
                orders.get_verified_order(o.reference_code, wrong)
            self.assertEqual(ctx.exception.code, "verification_failed")
        with self.assertRaises(ServiceError):
            orders.get_verified_order("HS-0000", "9840012345")  # same generic error: no existence leak

    def test_shipping_adds_tracking_number(self):
        o = self._order()
        o.order_status = "shipped"
        o.save()
        self.assertTrue(o.tracking_number.startswith("CHN-"))


class ReturnTests(SeededTestCase):
    def test_return_for_delivered_order(self):
        r = returns.create_return("HS-7310", "9876543210", "Crimson Linen Kurta", "exchange", "Need size L")
        self.assertTrue(r.reference_code.startswith("RR-"))
        self.assertEqual(r.order_item.variant.product.name, "Crimson Linen Kurta")

    def test_duplicate_blocked(self):
        returns.create_return("HS-7310", "9876543210", "kurta", "return", "Too big")
        with self.assertRaises(ServiceError) as ctx:
            returns.create_return("HS-7310", "9876543210", "kurta", "return", "Too big")
        self.assertEqual(ctx.exception.code, "duplicate")

    def test_not_delivered_rejected(self):
        with self.assertRaises(ServiceError) as ctx:
            returns.create_return("HS-8492", "9876543210", "dress", "return", "Too big")
        self.assertEqual(ctx.exception.code, "not_delivered")

    def test_window_closed(self):
        CustomerOrder.objects.filter(reference_code="HS-7310").update(delivered_at=timezone.now() - timedelta(days=20))
        with self.assertRaises(ServiceError) as ctx:
            returns.create_return("HS-7310", "9876543210", "kurta", "return", "Too big")
        self.assertEqual(ctx.exception.code, "window_closed")

    def test_wrong_contact_or_item(self):
        with self.assertRaises(ServiceError):
            returns.create_return("HS-7310", "9000000000", "kurta", "return", "x y z")
        with self.assertRaises(ServiceError) as ctx:
            returns.create_return("HS-7310", "9876543210", "jeans", "return", "Too big")
        self.assertEqual(ctx.exception.code, "item_not_found")
