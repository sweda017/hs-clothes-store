"""python manage.py seed_clothing  - loads the HS Clothes Store demo data (safe to re-run)."""
import random
import shutil
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from clothing.models import (Brand, BusinessFAQ, Campaign, ClothingCategory, Customer, CustomerOrder, OrderItem,
                             Product, ProductReview, ProductVariant, ReturnRequest, SizeChart)

IMG = Path(settings.BASE_DIR) / "seed_data" / "images"

CATS = {"Women": ["Dresses", "Kurtas", "Skirts"], "Men": ["Jeans", "Shirts", "T-Shirts", "Trousers"],
        "Kids": ["T-Shirts", "Dungarees", "Dresses"]}
BRANDS = {"HS Originals": "Everyday wardrobes designed in Chennai",
          "HS Denim Works": "Denim & trousers cut and finished in Chennai",
          "HS Little": "Soft, durable kids wear designed in Chennai"}

# name, top, sub, brand, price, colour, badge, image, code, {size: stock}, description
PRODUCTS = [
    ("Black Casual Dress", "Women", "Dresses", "HS Originals", 999, "Black", "Bestseller", "black_dress.jpg", "BCD",
     {"S": 6, "M": 12, "L": 5, "XL": 3},
     "Breathable 100% cotton-linen midi dress with an effortless A-line drape, side pockets and pre-washed softness for Chennai summers."),
    ("Crimson Linen Kurta", "Women", "Kurtas", "HS Originals", 1399, "Crimson", "", "crimson_kurta.png", "CLK",
     {"S": 4, "M": 9, "L": 6, "XL": 2}, "Tailored handloom linen straight kurta with a subtle mandarin collar and side slits."),
    ("Ivory Cotton Maxi Dress", "Women", "Dresses", "HS Originals", 1299, "Ivory", "New", "ivory_maxi_dress.png", "IMD",
     {"S": 5, "M": 8, "L": 4, "XL": 0}, "Floor-length ivory cotton maxi dress with a gathered skirt, soft lining and a flattering waist seam."),
    ("Mustard Cotton Kurti", "Women", "Kurtas", "HS Originals", 1099, "Mustard", "", "mustard_kurti.png", "MCK",
     {"S": 7, "M": 10, "L": 8, "XL": 5}, "Easy everyday cotton kurti in warm mustard with a clean placket and 3/4 sleeves."),
    ("Navy Pleated Midi Skirt", "Women", "Skirts", "HS Originals", 899, "Navy", "", "navy_skirt.png", "NPS",
     {"S": 6, "M": 9, "L": 7, "XL": 3}, "Knife-pleated midi skirt in fluid navy fabric with an elasticated back waistband."),
    ("Blue Denim Jeans", "Men", "Jeans", "HS Denim Works", 1499, "Indigo", "Bestseller", "blue_jeans.png", "BDJ",
     {"30": 8, "32": 10, "34": 4, "36": 0}, "Straight-fit indigo selvedge denim crafted for all-day comfort."),
    ("Olive Utility Overshirt", "Men", "Shirts", "HS Originals", 1699, "Olive", "", "olive_overshirt.png", "OUO",
     {"M": 7, "L": 5, "XL": 3}, "Structured cotton twill overshirt with dual chest pockets and button-down flaps."),
    ("White Linen Shirt", "Men", "Shirts", "HS Originals", 1299, "White", "", "white_linen_shirt.png", "WLS",
     {"S": 5, "M": 9, "L": 8, "XL": 4}, "Lightweight pure-linen shirt in crisp white; breathable and made for humid days."),
    ("Beige Slim Chinos", "Men", "Trousers", "HS Denim Works", 1399, "Beige", "", "beige_chinos.png", "BSC",
     {"30": 6, "32": 9, "34": 7, "36": 3}, "Stretch-cotton slim chinos in warm beige with a clean flat front."),
    ("Grey Cotton T-Shirt", "Men", "T-Shirts", "HS Originals", 599, "Grey", "", "grey_tshirt.png", "GCT",
     {"S": 10, "M": 14, "L": 9, "XL": 6}, "Heavyweight 100% cotton crew-neck tee with a chest pocket."),
    ("Kids Graphic Cotton T-Shirt", "Kids", "T-Shirts", "HS Little", 499, "Crimson", "", "kids_tshirt.png", "KGT",
     {"4Y": 9, "6Y": 7, "8Y": 5, "10Y": 4}, "Soft 100% organic cotton crew-neck tee with a star print, for everyday play."),
    ("Kids Denim Dungaree Set", "Kids", "Dungarees", "HS Little", 1199, "Indigo", "New", "kids_dungaree.png", "KDD",
     {"4Y": 5, "6Y": 6, "8Y": 3}, "Adjustable indigo denim dungaree paired with an ivory cotton tee."),
    ("Kids Yellow Cotton Frock", "Kids", "Dresses", "HS Little", 799, "Yellow", "", "kids_frock.png", "KYF",
     {"4Y": 6, "6Y": 8, "8Y": 4}, "Cheerful yellow cotton frock with a bow at the waist and a twirl-ready skirt."),
]

# what a piece costs us, as a share of the selling price (the dungaree set is deliberately thin so profit reports show a loss maker)
COST_RATIO = {"Kids Denim Dungaree Set": 0.98, "Blue Denim Jeans": 0.58, "Grey Cotton T-Shirt": 0.5, "Black Casual Dress": 0.52}
CAMPAIGNS = [("WELCOME10", "Welcome offer", 10), ("FESTIVE20", "Festive sale", 20), ("SUMMER15", "Summer clearance", 15)]
CUSTOMERS = [("Ananya Sharma", "Chennai", 29), ("Karthik Raja", "Chennai", 34), ("Divya Menon", "Coimbatore", 26), ("Mohammed Faizal", "Chennai", 41), ("Priya Lakshmi", "Madurai", 23),
             ("Suresh Kumar", "Bengaluru", 38), ("Meena Iyer", "Chennai", 47), ("Arjun Nair", "Hyderabad", 31), ("Nisha Fernando", "Chennai", 22), ("Vignesh Babu", "Trichy", 28),
             ("Lakshmi Narayanan", "Chennai", 52), ("Harini Rao", "Bengaluru", 25), ("Sanjay Patel", "Chennai", 36), ("Fathima Begum", "Chennai", 33)]
REVIEWS = {5: ["Lovely fabric and perfect fit.", "Great quality, very soft cotton.", "Looks exactly like the photo, love it.", "Excellent stitching and quality."],
           4: ["Good quality, fits well.", "Nice product, delivery was quick.", "Comfortable fabric, happy with it."],
           3: ["Okay quality but colour a bit different from the photo.", "Average fabric, size runs slightly small."],
           2: ["Size runs small, had to exchange.", "Fabric feels thin, quality could be better.", "Delivery was late and colour looks different."],
           1: ["Poor stitching, torn after one wash.", "Very tight fit, wrong size chart."]}
RETURN_REASONS = ["Size too small", "Size too big", "Fabric quality not good", "Colour different from photo", "Changed my mind"]

# size, alt, chest(min,max), waist, hip, height, weight
CHARTS = {
    "Women": [("S", "", (84, 88), (66, 70), (90, 94), (155, 163), (45, 53)),
              ("M", "", (90, 94), (72, 76), (96, 100), (160, 168), (53, 63)),
              ("L", "", (96, 102), (78, 84), (102, 108), (165, 173), (63, 74)),
              ("XL", "", (104, 110), (86, 92), (110, 116), (168, 178), (74, 88))],
    "Men": [("S", "30", (88, 92), (74, 78), (92, 96), (163, 170), (55, 64)),
            ("M", "32", (92, 98), (79, 83), (96, 100), (168, 175), (64, 74)),
            ("L", "34", (98, 104), (84, 89), (100, 106), (172, 180), (74, 85)),
            ("XL", "36", (104, 110), (91, 96), (106, 112), (176, 186), (85, 98))],
    "Kids": [("4Y", "", (56, 58), (52, 54), (58, 60), (100, 109), (14, 18)),
             ("6Y", "", (60, 64), (54, 56), (62, 66), (110, 123), (18, 23)),
             ("8Y", "", (66, 70), (57, 59), (68, 72), (124, 137), (23, 31)),
             ("10Y", "", (72, 76), (60, 62), (74, 78), (138, 150), (31, 40))],
}

FAQS = [
    ("How long does delivery take?", "We ship from our Chennai store. Delivery takes 1–2 business days in Chennai, 2–3 days across Tamil Nadu and 3–5 business days in the rest of India. Shipping is free."),
    ("Do you offer Cash on Delivery?", "Yes. In this version of the store orders are reserved online and you pay on delivery (cash on delivery). There is no online payment gateway yet."),
    ("How do I care for handloom linen?", "Gentle cold machine wash or hand wash with mild detergent, then line dry in the shade. Iron on a medium setting while slightly damp."),
    ("Where is your store and what are the timings?", "HS Clothes Store, 42 Usman Road, T. Nagar, Chennai, Tamil Nadu 600017. Open 10 AM – 8 PM IST, every day."),
    ("How can I contact you?", "Call +91 44 4000 0000 or email hello@hsclothes.example during store hours (10 AM – 8 PM IST), or tap Staff in the chat."),
    ("How do I choose my size?", "Use the AI Size Finder on any product page or ask the chatbot to 'recommend my size'. Share your height, weight and preferred fit and we'll match it to our size chart."),
    ("Can I cancel an order?", "Orders can be cancelled before they are shipped. Message us here with your order code and the phone number used at checkout and our team will help."),
    ("Do you deliver outside Tamil Nadu?", "Yes, we deliver all across India from our Chennai warehouse."),
    ("What fabrics do you use?", "Mostly breathable cottons, linens and selvedge denim, chosen for India's warm and humid climate."),
    ("Do you have a physical store in Chennai?", "Yes — our flagship store is in T. Nagar, Chennai. Walk in for fittings and to see the full range."),
]


class Command(BaseCommand):
    help = "Load HS Clothes Store demo data"

    def add_arguments(self, parser):
        parser.add_argument("--no-admin", action="store_true", help="do not create the demo admin user")
        parser.add_argument("--if-empty", action="store_true", help="do nothing when products already exist (safe for deploys)")

    def handle(self, *args, **opts):
        if opts["if_empty"] and Product.objects.exists():
            self.stdout.write("Products already exist - skipping seed.")
            return
        media = Path(settings.MEDIA_ROOT) / "products"
        media.mkdir(parents=True, exist_ok=True)
        for f in IMG.glob("*"):
            shutil.copy(f, media / f.name)

        cats = {}
        for i, (top, subs) in enumerate(CATS.items()):
            t, _ = ClothingCategory.objects.get_or_create(name=top, parent=None, defaults={"display_order": i, "description": f"{top} clothing"})
            cats[(top, None)] = t
            for j, s in enumerate(subs):
                cats[(top, s)], _ = ClothingCategory.objects.get_or_create(name=s, parent=t, defaults={"display_order": j})
        brands = {n: Brand.objects.get_or_create(name=n, defaults={"city": "Chennai", "description": d})[0] for n, d in BRANDS.items()}

        for name, top, sub, brand, price, colour, badge, img, code, sizes, desc in PRODUCTS:
            p, _ = Product.objects.update_or_create(name=name, defaults=dict(
                category=cats[(top, sub)], brand=brands[brand], price=price, cost_price=round(price * COST_RATIO.get(name, 0.55)), colour_family=colour, badge=badge,
                description=desc, image=f"products/{img}", is_active=True))
            for size, stock in sizes.items():
                ProductVariant.objects.update_or_create(
                    sku=f"HS-{top[0]}-{code}-{size}", defaults=dict(product=p, size=size, colour=colour, stock_quantity=stock))

        for top, rows in CHARTS.items():
            for i, (size, alt, ch, wa, hi, he, we) in enumerate(rows):
                SizeChart.objects.update_or_create(category=cats[(top, None)], size=size, defaults=dict(
                    alt_size=alt, chest_min_cm=ch[0], chest_max_cm=ch[1], waist_min_cm=wa[0], waist_max_cm=wa[1],
                    hip_min_cm=hi[0], hip_max_cm=hi[1], height_min_cm=he[0], height_max_cm=he[1],
                    weight_min_kg=we[0], weight_max_kg=we[1], display_order=i))

        BusinessFAQ.objects.all().delete()
        for i, (q, a) in enumerate(FAQS):
            BusinessFAQ.objects.create(question=q, answer=a, display_order=i)

        self._demo_orders()
        self._demo_history()
        self._groups()
        if not opts["no_admin"] and settings.DEBUG and not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "admin@hsclothes.example", "admin12345")
            self.stdout.write(self.style.WARNING("Created demo admin user: admin / admin12345 (change it!)"))
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {Product.objects.count()} products, {ProductVariant.objects.count()} variants, "
            f"{BusinessFAQ.objects.count()} FAQs. Demo orders: HS-8492 (shipped), HS-7310 (delivered) · phone 9876543210"))

    def _demo_orders(self):
        cust, _ = Customer.objects.get_or_create(phone="9876543210", defaults={"name": "Ananya Sharma", "email": "ananya@example.com"})
        for code, status, prod, size, days, tracking in (("HS-8492", "shipped", "Black Casual Dress", "M", 1, "CHN-4490128"),
                                                          ("HS-7310", "delivered", "Crimson Linen Kurta", "M", 6, "CHN-3318890")):
            if CustomerOrder.objects.filter(reference_code=code).exists():
                continue
            v = ProductVariant.objects.get(product__name=prod, size=size)
            o = CustomerOrder.objects.create(customer=cust, reference_code=code, order_status=status, tracking_number=tracking,
                                             delivery_address="14 Eldams Road, Teynampet, Chennai 600018", total_amount=v.product.price)
            OrderItem.objects.create(order=o, variant=v, quantity=1, unit_price=v.product.price)
            CustomerOrder.objects.filter(pk=o.pk).update(created_at=timezone.now() - timedelta(days=days + 3))
            if status == "delivered":
                CustomerOrder.objects.filter(pk=o.pk).update(delivered_at=timezone.now() - timedelta(days=3))

    def _groups(self):
        owner, _ = Group.objects.get_or_create(name="Owner")
        owner.permissions.set(Permission.objects.filter(content_type__app_label="clothing"))
        staff, _ = Group.objects.get_or_create(name="Staff")
        staff.permissions.set(Permission.objects.filter(
            content_type__app_label="clothing",
            content_type__model__in=["customerorder", "returnrequest", "productvariant", "conversation", "handoffrequest", "chatmessage", "product", "customer"],
            codename__regex=r"^(view|change)_"))

    def _demo_history(self):
        """~3 months of orders, returns, reviews and offers so the admin dashboard and chatbot have real numbers."""
        for code, name, pc in CAMPAIGNS:
            Campaign.objects.get_or_create(code=code, defaults={"name": name, "discount_percent": pc})
        Customer.objects.filter(phone="9876543210").update(city="Chennai", age=29)
        for it in OrderItem.objects.filter(unit_cost=0).select_related("variant__product"):  # older orders: fill in cost
            OrderItem.objects.filter(pk=it.pk).update(unit_cost=it.variant.product.cost_price)
        if CustomerOrder.objects.count() > 10:
            return
        rnd, now = random.Random(7), timezone.now()
        custs = [Customer.objects.get_or_create(phone=f"98{40000000 + i * 7919}"[:10], defaults={"name": n, "city": c, "age": a, "email": f"{n.split()[0].lower()}@example.com"})[0]
                 for i, (n, c, a) in enumerate(CUSTOMERS)]
        variants = list(ProductVariant.objects.select_related("product"))
        weights = [3 if v.product.badge == "Bestseller" else 1 for v in variants]
        camps = list(Campaign.objects.all())
        used = set(CustomerOrder.objects.values_list("reference_code", flat=True))
        delivered = []
        for age in range(89, -1, -1):
            for _ in range(rnd.choice([0, 1, 1, 2, 2, 3]) if age else rnd.choice([2, 3, 4])):
                cust = rnd.choice(custs[:6] if rnd.random() < 0.45 else custs)
                code = next(c for c in (f"HS-{rnd.randint(1000, 9999)}" for _ in iter(int, 1)) if c not in used)
                used.add(code)
                picks = rnd.choices(variants, weights, k=rnd.choice([1, 1, 1, 2, 3]))
                camp = rnd.choice(camps) if rnd.random() < 0.28 else None
                gross = sum(v.product.price for v in picks)
                disc = round(gross * camp.discount_percent / 100) if camp else 0
                status = ("delivered" if rnd.random() < 0.9 else "cancelled") if age > 9 else rnd.choice(["delivered", "shipped", "shipped", "packed"]) if age > 2 else rnd.choice(["placed", "placed", "packed"])
                if age in (5, 6) and rnd.random() < 0.5:
                    status = "placed"  # a couple of delayed orders
                o = CustomerOrder.objects.create(customer=cust, reference_code=code, order_status=status, delivery_address=f"{rnd.randint(1, 99)} Main Road, {cust.city} 600{rnd.randint(1, 99):03d}",
                                                 total_amount=gross - disc, discount_amount=disc, campaign=camp, payment_method=rnd.choices(["cod", "upi", "card"], [55, 35, 10])[0])
                items = [OrderItem.objects.create(order=o, variant=v, quantity=1, unit_price=v.product.price, unit_cost=v.product.cost_price) for v in picks]
                when = now - timedelta(days=age, hours=rnd.randint(0, 9))
                CustomerOrder.objects.filter(pk=o.pk).update(created_at=when, delivered_at=when + timedelta(days=3) if status == "delivered" else None)
                if status == "delivered":
                    delivered += [(o, it, cust, when) for it in items]
        for o, it, cust, when in delivered:
            if rnd.random() < 0.5:
                r = rnd.choices([5, 4, 3, 2, 1], [40, 30, 12, 12, 6])[0]
                rv = ProductReview.objects.create(product=it.variant.product, customer=cust, rating=r, comment=rnd.choice(REVIEWS[r]))
                ProductReview.objects.filter(pk=rv.pk).update(created_at=when + timedelta(days=4))
            if rnd.random() < 0.08 and (now - when).days < 14 + 3:
                rr = ReturnRequest.objects.create(order=o, order_item=it, reference_code=f"RR-{rnd.randint(1000, 9999)}", request_type=rnd.choice(["return", "return", "exchange"]),
                                                  reason=rnd.choice(RETURN_REASONS), status=rnd.choice(["requested", "approved", "completed", "completed", "rejected"]))
                ReturnRequest.objects.filter(pk=rr.pk).update(created_at=when + timedelta(days=5))
