import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from clothing.models import ProductVariant, Customer
from owner.models import Order, Item, Return, Review, Cost

class Command(BaseCommand):
    help = "Add made-up orders, returns and reviews for trying the owner assistant."
    def handle(self, *args, **kw):
        if Order.objects.exists(): return self.stdout.write("Orders already exist; nothing added.")
        vs = list(ProductVariant.objects.select_related("product"))
        people = [Customer.objects.create(name=f"Demo customer {n}", phone=f"90000000{n:02}") for n in range(15)]
        for p in {v.product for v in vs}: Cost.objects.get_or_create(product=p, defaults={"price": p.price * 6 // 10})
        for n in range(80):
            v = random.choice(vs)
            o = Order.objects.create(customer=random.choice(people), created=timezone.now() - timedelta(random.randint(0, 120)),
                status=random.choice(["delivered"] * 6 + ["pending", "processing", "cancelled"]), payment=random.choice(["UPI", "Card", "COD"]),
                city=random.choice(["Chennai", "Madurai", "Coimbatore"]), age=random.randint(18, 50), discount=random.choice([0, 0, 0, 100]))
            i = Item.objects.create(order=o, variant=v, qty=random.randint(1, 3), price=v.product.price, cost=float(v.product.cost.price))
            if n % 10 == 0 and o.status == "delivered": Return.objects.create(item=i, reason=random.choice(["Size issue", "Colour differs"]), refund=i.price, refunded=True)
            if n % 3 == 0: Review.objects.create(product=v.product, rating=random.randint(2, 5), comment=random.choice(["Good quality fabric", "Fit is small", "Nice colour"]))
        self.stdout.write("Demo data added.")
