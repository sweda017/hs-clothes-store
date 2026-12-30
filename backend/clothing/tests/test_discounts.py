from ..admin_chat import engine
from ..admin_tools import build_admin_impls
from ..models import Conversation, Product
from .base import SeededTestCase


class DiscountChatTests(SeededTestCase):
    def say(self, text):
        conv = Conversation.objects.get_or_create(session_id="00000000-0000-0000-0000-000000000001", defaults={"state": {"admin": True}})[0]
        return engine(conv, text, build_admin_impls(conv))[0]

    def test_category_discounts(self):
        self.assertIn("20%", self.say("give 20% discount on women kurtas"))
        kurtas = Product.objects.filter(category__name="Kurtas", category__parent__name="Women")
        self.assertTrue(all(p.discount_percent == 20 for p in kurtas))
        self.assertFalse(Product.objects.filter(category__parent__name="Men", discount_percent__gt=0).exists())
        self.say("give 10% discount for Men and 15% for Kids")
        self.assertEqual(set(Product.objects.filter(category__parent__name="Men").values_list("discount_percent", flat=True)), {10})
        self.assertEqual(set(Product.objects.filter(category__parent__name="Kids").values_list("discount_percent", flat=True)), {15})
        self.say("remove discount from all categories")
        self.assertFalse(Product.objects.filter(discount_percent__gt=0).exists())
        self.assertIn("percentage", self.say("give discount on women"))
