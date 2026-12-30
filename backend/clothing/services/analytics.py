"""Owner analytics: one small function per business question (see TOPICS at the bottom).

Everything is calculated from the database. Each topic returns a "report":
{"headline": str, "kpis": [{label, value}], "table": {columns, rows}, "bars": [{label, value}], "note": str}
Revenue = orders that are not cancelled (after discounts). Profit = revenue - cost of goods sold.
"""
from collections import Counter, defaultdict
from datetime import timedelta
from types import SimpleNamespace

from django.utils import timezone

from ..models import (Campaign, ChatMessage, CustomerOrder, Customer, HandoffRequest, Product,
                      ProductReview, ProductVariant, ReturnRequest)

LOW = 3  # "low stock" means 1 to 3 units (same rule as the Stocks page)
SEASONS = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer",
           6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Festive (Oct-Nov)", 11: "Festive (Oct-Nov)"}
AGE_BANDS = [(0, 17, "Under 18"), (18, 24, "18-24"), (25, 34, "25-34"), (35, 44, "35-44"), (45, 200, "45+")]
PAY = {"cod": "Cash on delivery", "upi": "UPI", "card": "Card"}


def inr(n):
    """Indian digit grouping: 1234567 -> ₹12,34,567."""
    n = round(float(n or 0))
    s, neg = str(abs(n)), n < 0
    s = s if len(s) <= 3 else (",".join([s[:-3][max(i - 2, 0):i] for i in range(len(s[:-3]), 0, -2)][::-1]) + "," + s[-3:])
    return ("-₹" if neg else "₹") + s


def pct(a, b):
    return round(100 * a / b, 1) if b else 0.0


def rep(headline, kpis=None, cols=None, rows=None, bars=None, note=""):
    return {"headline": headline, "kpis": [{"label": k, "value": str(v)} for k, v in (kpis or [])],
            "table": {"columns": cols, "rows": [[str(c) for c in r] for r in rows]} if rows else None,
            "bars": [{"label": str(k), "value": round(float(v), 1)} for k, v in (bars or [])], "note": note}


def empty(what="data"):
    return rep(f"There is no {what} yet.")


class Biz:
    """Loads orders once; every topic reads from here."""

    def __init__(self):
        self.today = timezone.localdate()
        self.orders = list(CustomerOrder.objects.select_related("customer", "campaign").prefetch_related(
            "items__variant__product__category__parent", "items__variant__product__brand"))
        for o in self.orders:
            o.day = timezone.localtime(o.created_at).date()
        self.live = [o for o in self.orders if o.order_status != "cancelled"]
        self.L = []
        for o in self.live:
            items = list(o.items.all())
            gross = float(sum(i.unit_price * i.quantity for i in items)) or 1
            f = float(o.total_amount) / gross
            for i in items:
                p = i.variant.product
                self.L.append(SimpleNamespace(
                    o=o, p=p, cat=p.category.top_level.name, sub=p.category.name, brand=p.brand.name,
                    size=i.variant.size, colour=p.colour_family, qty=i.quantity, day=o.day, cust=o.customer,
                    rev=float(i.unit_price * i.quantity) * f, cost=float(i.unit_cost * i.quantity), variant=i.variant))
        self.products = list(Product.objects.filter(is_active=True).select_related("category__parent", "brand").prefetch_related("variants", "reviews"))
        self.revenue = sum(float(o.total_amount) for o in self.live)
        self.cogs = sum(l.cost for l in self.L)
        self.profit = self.revenue - self.cogs

    # ---- helpers
    def by(self, key, val="rev", lines=None):
        d = defaultdict(float)
        for l in (self.L if lines is None else lines):
            d[key(l)] += getattr(l, val) if isinstance(val, str) else val(l)
        return d

    def rev_between(self, a, b):
        return sum(float(o.total_amount) for o in self.live if a <= o.day <= b)

    def month_start(self, back=0):
        y, m = self.today.year, self.today.month - back
        while m < 1:
            y, m = y - 1, m + 12
        return self.today.replace(year=y, month=m, day=1)

    def month_key(self, d):
        return d.strftime("%Y-%m")

    def monthly(self, fn=lambda l: l.rev):
        d = defaultdict(float)
        for l in self.L:
            d[self.month_key(l.day)] += fn(l)
        return dict(sorted(d.items()))

    def prod_stats(self):
        s = {p.id: SimpleNamespace(p=p, qty=0, rev=0.0, cost=0.0, last=None) for p in self.products}
        for l in self.L:
            r = s.get(l.p.id)
            if r:
                r.qty += l.qty; r.rev += l.rev; r.cost += l.cost
                r.last = max(r.last or l.day, l.day)
        for r in s.values():
            r.profit = r.rev - r.cost
            r.stock = sum(v.stock_quantity for v in r.p.variants.all())
            r.ratings = [x.rating for x in r.p.reviews.all()]
        return list(s.values())

    def variants(self):
        return list(ProductVariant.objects.filter(product__is_active=True).select_related("product__category__parent"))


def top(d, n=5, rev=True):
    return sorted(d.items(), key=lambda kv: -kv[1] if rev else kv[1])[:n]


# ------------------------------------------------------------------ SALES
def total_revenue(b):
    units = sum(l.qty for l in b.L)
    return rep(f"Total sales revenue is {inr(b.revenue)} from {len(b.live)} orders ({units} items).",
               [("Revenue", inr(b.revenue)), ("Orders", len(b.live)), ("Items sold", units)]) if b.live else empty("sales")


def today_sales(b):
    o = [x for x in b.live if x.day == b.today]
    return rep(f"Today's sales: {inr(sum(float(x.total_amount) for x in o))} from {len(o)} orders.",
               [("Today's sales", inr(sum(float(x.total_amount) for x in o))), ("Orders today", len(o))])


def month_sales(b):
    a = b.month_start()
    o = [x for x in b.live if x.day >= a]
    v = sum(float(x.total_amount) for x in o)
    return rep(f"Sales so far in {a.strftime('%B %Y')}: {inr(v)} from {len(o)} orders.", [("This month", inr(v)), ("Orders", len(o))])


def best_month(b):
    m = b.monthly()
    if not m:
        return empty("sales")
    k, v = max(m.items(), key=lambda kv: kv[1])
    return rep(f"{k} had the highest sales: {inr(v)}.", bars=list(m.items()), note="Bars show revenue in ₹ per month.")


def best_day(b):
    d = b.by(lambda l: l.day)
    if not d:
        return empty("sales")
    t = top(d, 5)
    return rep(f"The highest-selling day was {t[0][0]:%d %b %Y} with {inr(t[0][1])}.", cols=["Day", "Revenue"], rows=[(f"{k:%d %b %Y}", inr(v)) for k, v in t])


def avg_daily(b):
    if not b.live:
        return empty("sales")
    days = (b.today - min(o.day for o in b.live)).days + 1
    return rep(f"Average daily revenue is {inr(b.revenue / days)} over {days} days.", [("Avg per day", inr(b.revenue / days)), ("Days", days), ("Revenue", inr(b.revenue))])


def orders_today(b):
    n = len([o for o in b.orders if o.day == b.today])
    return rep(f"{n} orders were placed today.", [("Orders today", n)])


def completed_orders(b):
    n = len([o for o in b.orders if o.order_status == "delivered"])
    return rep(f"{n} orders are completed (delivered) out of {len(b.orders)} total.", [("Delivered", n), ("All orders", len(b.orders))])


def payment_methods(b):
    c = Counter(PAY.get(o.payment_method, o.payment_method) for o in b.live)
    if not c:
        return empty("orders")
    return rep(f"{c.most_common(1)[0][0]} is the most used payment method.", cols=["Method", "Orders", "Share"], rows=[(k, v, f"{pct(v, len(b.live))}%") for k, v in c.most_common()])


def _compare(b):
    a, d = b.month_start(), b.today.day
    prev = b.month_start(1)
    this = b.rev_between(a, b.today)
    last_same = b.rev_between(prev, prev.replace(day=min(d, 28)))
    last_full = b.rev_between(prev, a - timedelta(days=1))
    return this, last_same, last_full


def month_compare(b):
    this, same, full = _compare(b)
    return rep(f"This month so far: {inr(this)}; last month's same days: {inr(same)} (full last month {inr(full)}).",
               [("This month so far", inr(this)), ("Last month, same days", inr(same)), ("Last month (full)", inr(full))])


def growth(b):
    this, same, _ = _compare(b)
    if not same:
        return rep("There are no sales in the same period last month to compare with.", [("This month so far", inr(this))])
    g = pct(this - same, same)
    return rep(f"Sales growth is {g}% compared with the same days last month.", [("Growth", f"{g}%"), ("This month", inr(this)), ("Last month, same days", inr(same))])


def best_season(b):
    d = b.by(lambda l: SEASONS[l.day.month])
    if not d:
        return empty("sales")
    t = top(d, 4)
    return rep(f"{t[0][0]} generates the highest sales ({inr(t[0][1])}).", cols=["Season", "Revenue"], rows=[(k, inr(v)) for k, v in t])


# ------------------------------------------------------------------ PRODUCTS
def _ranked(b, key, rev=True, n=5):
    return sorted(b.prod_stats(), key=lambda s: (-key(s) if rev else key(s), s.p.name))[:n]


def top_product(b):
    s = _ranked(b, lambda s: s.rev, n=1)
    return rep(f"{s[0].p.name} has the highest sales: {inr(s[0].rev)} ({s[0].qty} items).", [("Revenue", inr(s[0].rev)), ("Units", s[0].qty)]) if s and s[0].qty else empty("sales")


def lowest_product(b):
    t = _ranked(b, lambda s: s.rev, rev=False)
    return rep(f"{t[0].p.name} has the lowest sales ({inr(t[0].rev)}).", cols=["Product", "Units", "Revenue"], rows=[(s.p.name, s.qty, inr(s.rev)) for s in t]) if t else empty("products")


def top5_products(b):
    t = _ranked(b, lambda s: s.qty)
    return rep("Top 5 best-selling products by units:", cols=["Product", "Units", "Revenue"], rows=[(s.p.name, s.qty, inr(s.rev)) for s in t], bars=[(s.p.name, s.qty) for s in t])


def top_category(b):
    d = b.by(lambda l: f"{l.cat} · {l.sub}")
    if not d:
        return empty("sales")
    t = top(d, 8)
    return rep(f"{t[0][0]} generates the highest revenue ({inr(t[0][1])}).", cols=["Category", "Revenue"], rows=[(k, inr(v)) for k, v in t], bars=t)


def top_profit_product(b):
    t = _ranked(b, lambda s: s.profit)
    return rep(f"{t[0].p.name} has the highest profit: {inr(t[0].profit)}.", cols=["Product", "Profit", "Margin"], rows=[(s.p.name, inr(s.profit), f"{pct(s.profit, s.rev)}%") for s in t]) if t and t[0].qty else empty("sales")


def lowest_profit_product(b):
    t = [s for s in _ranked(b, lambda s: s.profit, rev=False, n=99) if s.qty][:5]
    return rep(f"{t[0].p.name} has the lowest profit: {inr(t[0].profit)}.", cols=["Product", "Profit", "Margin"], rows=[(s.p.name, inr(s.profit), f"{pct(s.profit, s.rev)}%") for s in t]) if t else empty("sales")


def not_selling(b):
    cut = b.today - timedelta(days=30)
    t = [s for s in b.prod_stats() if not s.last or s.last < cut]
    return rep(f"{len(t)} products had no sales in the last 30 days." if t else "Every product sold at least once in the last 30 days.",
               cols=["Product", "Stock", "Last sold"], rows=[(s.p.name, s.stock, f"{s.last:%d %b}" if s.last else "never") for s in t]) if t else rep("Every product sold at least once in the last 30 days.")


def best_brand(b):
    d, pr = b.by(lambda l: l.brand), b.by(lambda l: l.brand, lambda l: l.rev - l.cost)
    if not d:
        return empty("sales")
    t = top(d, 5)
    return rep(f"{t[0][0]} is the best-performing brand ({inr(t[0][1])} revenue).", cols=["Brand", "Revenue", "Profit"], rows=[(k, inr(v), inr(pr[k])) for k, v in t])


def popular_size(b):
    d = b.by(lambda l: l.size, "qty")
    if not d:
        return empty("sales")
    t = top(d, 8)
    return rep(f"Size {t[0][0]} is the most popular ({int(t[0][1])} items sold).", cols=["Size", "Units"], rows=[(k, int(v)) for k, v in t], bars=t)


def popular_colour(b):
    d = b.by(lambda l: l.colour, "qty")
    if not d:
        return empty("sales")
    t = top(d, 8)
    return rep(f"{t[0][0]} is the most preferred colour ({int(t[0][1])} items sold).", cols=["Colour", "Units"], rows=[(k, int(v)) for k, v in t], bars=t)


def total_products(b):
    allp = Product.objects.count()
    return rep(f"{len(b.products)} products are active in the store ({allp - len(b.products)} hidden).",
               [("Active products", len(b.products)), ("Hidden", allp - len(b.products)), ("Variants (size/colour)", ProductVariant.objects.count())])


def most_reviewed(b):
    t = _ranked(b, lambda s: len(s.ratings))
    return rep(f"{t[0].p.name} has the most reviews ({len(t[0].ratings)}).", cols=["Product", "Reviews", "Avg rating"], rows=[(s.p.name, len(s.ratings), round(sum(s.ratings) / len(s.ratings), 1) if s.ratings else "-") for s in t]) if t and t[0].ratings else empty("reviews")


# ------------------------------------------------------------------ INVENTORY
def total_stock(b):
    v = b.variants()
    return rep(f"{sum(x.stock_quantity for x in v)} units are in stock across {len(v)} size/colour variants.", [("Units in stock", sum(x.stock_quantity for x in v)), ("Variants", len(v))])


def _vrows(v):
    return [(x.product.name, x.size, x.stock_quantity, x.sku) for x in v]


def out_of_stock(b):
    v = [x for x in b.variants() if x.stock_quantity == 0]
    return rep(f"{len(v)} variants are out of stock." if v else "Nothing is out of stock.", cols=["Product", "Size", "Stock", "SKU"], rows=_vrows(v)) if v else rep("Nothing is out of stock.")


def low_stock(b):
    v = sorted([x for x in b.variants() if 0 < x.stock_quantity <= LOW], key=lambda x: x.stock_quantity)
    return rep(f"{len(v)} variants have low stock (1 to {LOW} units)." if v else "No variant is running low.", cols=["Product", "Size", "Stock", "SKU"], rows=_vrows(v)) if v else rep("No variant is running low.")


def need_restock(b):
    cut = b.today - timedelta(days=30)
    sold = b.by(lambda l: l.variant.id, "qty", [l for l in b.L if l.day >= cut])
    v = sorted([x for x in b.variants() if x.stock_quantity <= LOW], key=lambda x: (x.stock_quantity, -sold.get(x.id, 0)))
    return rep(f"{len(v)} variants need restocking (stock {LOW} or less).", cols=["Product", "Size", "Stock", "Sold (30 days)"], rows=[(x.product.name, x.size, x.stock_quantity, int(sold.get(x.id, 0))) for x in v]) if v else rep("Nothing needs restocking right now.")


def stock_value(b):
    v = b.variants()
    cost = sum(x.stock_quantity * float(x.product.cost_price) for x in v)
    retail = sum(x.stock_quantity * float(x.product.price) for x in v)
    return rep(f"Stock is worth {inr(retail)} at selling price ({inr(cost)} at cost).", [("At selling price", inr(retail)), ("At cost", inr(cost))],
               note="Cost is 0 for products without a cost price - set it in Catalog." if not cost else "")


def top_inventory_category(b):
    d = defaultdict(int)
    for x in b.variants():
        d[x.product.category.top_level.name] += x.stock_quantity
    t = top(d, 5)
    return rep(f"{t[0][0]} holds the most inventory ({t[0][1]} units).", cols=["Category", "Units"], rows=t, bars=t) if t else empty("stock")


def excess_inventory(b):
    cut = b.today - timedelta(days=60)
    sold = b.by(lambda l: l.variant.id, "qty", [l for l in b.L if l.day >= cut])
    v = [x for x in b.variants() if x.stock_quantity >= 10 and sold.get(x.id, 0) <= x.stock_quantity / 5]
    return rep(f"{len(v)} variants look overstocked (10+ units, slow sales in 60 days).", cols=["Product", "Size", "Stock", "Sold (60 days)"], rows=[(x.product.name, x.size, x.stock_quantity, int(sold.get(x.id, 0))) for x in v]) if v else rep("No excess inventory found.")


def size_availability(b):
    d = defaultdict(int)
    for x in b.variants():
        d[x.size] += x.stock_quantity
    return rep("Units available in each size:", cols=["Size", "Units"], rows=sorted(d.items()), bars=sorted(d.items())) if d else empty("stock")


def old_stock(b):
    t = sorted([s for s in b.prod_stats() if s.stock > 0], key=lambda s: s.p.created_at)[:8]
    return rep("Products that have been in stock the longest:", cols=["Product", "Added", "Units", "Last sold"], rows=[(s.p.name, f"{timezone.localtime(s.p.created_at):%d %b %Y}", s.stock, f"{s.last:%d %b}" if s.last else "never") for s in t]) if t else empty("stock")


def stock_availability(b):
    t = sorted(b.prod_stats(), key=lambda s: s.stock)
    return rep("Current stock availability per product:", cols=["Product", "Units", "Status"], rows=[(s.p.name, s.stock, "Out of stock" if not s.stock else "Low" if s.stock <= LOW * 2 else "In stock") for s in t])


# ------------------------------------------------------------------ CUSTOMERS
def _cust(b):
    d = {}
    for o in b.live:
        c = d.setdefault(o.customer_id, SimpleNamespace(c=o.customer, n=0, spend=0.0, last=o.day))
        c.n += 1; c.spend += float(o.total_amount); c.last = max(c.last, o.day)
    return list(d.values())


def total_customers(b):
    n = Customer.objects.count()
    return rep(f"{n} customers are registered ({len(_cust(b))} have bought something).", [("Customers", n), ("Buyers", len(_cust(b)))])


def new_customers_month(b):
    a = b.month_start()
    n = len([c for c in Customer.objects.all() if timezone.localtime(c.created_at).date() >= a])
    return rep(f"{n} new customers joined in {a.strftime('%B %Y')}.", [("New this month", n)])


def top10_customers(b):
    t = sorted(_cust(b), key=lambda c: -c.spend)[:10]
    return rep("Top customers by spending:", cols=["Customer", "Orders", "Spent"], rows=[(c.c.name or c.c.phone, c.n, inr(c.spend)) for c in t]) if t else empty("customers")


def frequent_customer(b):
    t = sorted(_cust(b), key=lambda c: (-c.n, -c.spend))[:5]
    return rep(f"{t[0].c.name or t[0].c.phone} is the most frequent customer ({t[0].n} orders).", cols=["Customer", "Orders", "Spent"], rows=[(c.c.name or c.c.phone, c.n, inr(c.spend)) for c in t]) if t else empty("customers")


def inactive_customers(b):
    cut = b.today - timedelta(days=60)
    t = [c for c in _cust(b) if c.last < cut]
    return rep(f"{len(t)} customers have not purchased in 60 days.", cols=["Customer", "Phone", "Last order"], rows=[(c.c.name, c.c.phone, f"{c.last:%d %b %Y}") for c in t][:15]) if t else rep("Every customer has purchased in the last 60 days.")


def avg_customer_spend(b):
    c = _cust(b)
    return rep(f"Average spend per customer is {inr(sum(x.spend for x in c) / len(c))}.", [("Avg spend", inr(sum(x.spend for x in c) / len(c))), ("Buyers", len(c))]) if c else empty("customers")


def retention(b):
    c = _cust(b)
    rep_n = len([x for x in c if x.n >= 2])
    return rep(f"Customer retention (repeat) rate is {pct(rep_n, len(c))}%.", [("Repeat customers", rep_n), ("Buyers", len(c)), ("Retention", f"{pct(rep_n, len(c))}%")],
               note="Retention = customers with 2 or more orders / all customers who bought.") if c else empty("customers")


def repeat_customers(b):
    t = sorted([x for x in _cust(b) if x.n >= 2], key=lambda c: -c.n)
    return rep(f"{len(t)} customers have ordered more than once.", cols=["Customer", "Orders", "Spent"], rows=[(c.c.name or c.c.phone, c.n, inr(c.spend)) for c in t[:10]]) if t else rep("No customer has ordered twice yet.")


def top_age_group(b):
    d = defaultdict(float)
    for o in b.live:
        if o.customer.age:
            d[next(n for lo, hi, n in AGE_BANDS if lo <= o.customer.age <= hi)] += float(o.total_amount)
    if not d:
        return rep("Customer age is not recorded yet, so I can't answer this.", note="Add an age on the customer in Django admin to enable this report.")
    t = top(d, 5)
    return rep(f"The {t[0][0]} age group buys the most ({inr(t[0][1])}).", cols=["Age group", "Revenue"], rows=[(k, inr(v)) for k, v in t], bars=t)


def top_location(b):
    d = defaultdict(float)
    for o in b.live:
        d[o.customer.city or "Unknown"] += float(o.total_amount)
    t = top(d, 6)
    return rep(f"{t[0][0]} generates the highest sales ({inr(t[0][1])}).", cols=["City", "Revenue"], rows=[(k, inr(v)) for k, v in t], bars=t) if t else empty("sales")


def clv(b):
    c = _cust(b)
    if not c:
        return empty("customers")
    spend = sum(x.spend for x in c) / len(c)
    return rep(f"Average customer lifetime value is {inr(spend)} (about {inr(spend * (b.profit / b.revenue if b.revenue else 0))} profit).",
               [("Avg lifetime value", inr(spend)), ("Avg orders", round(sum(x.n for x in c) / len(c), 1))], note="Based on all orders so far.")


# ------------------------------------------------------------------ ORDERS
def _count(b, status, label):
    n = len([o for o in b.orders if o.order_status == status])
    return rep(f"{n} orders are {label}.", [(label.capitalize(), n)])


def pending_orders(b):
    return _count(b, "placed", "pending")


def delivered_orders(b):
    return _count(b, "delivered", "delivered")


def cancelled_orders(b):
    return _count(b, "cancelled", "cancelled")


def processing_orders(b):
    return _count(b, "packed", "processing (packed)")


def total_order_value(b):
    return rep(f"Total order value is {inr(b.revenue)} ({len(b.live)} orders, cancelled excluded).", [("Order value", inr(b.revenue)), ("Orders", len(b.live))])


def delayed_orders(b):
    t = [o for o in b.orders if (o.order_status in ("placed", "packed") and (b.today - o.day).days > 2) or (o.order_status == "shipped" and (b.today - o.day).days > 5)]
    return rep(f"{len(t)} orders are delayed.", cols=["Order", "Status", "Placed", "Customer"], rows=[(o.reference_code, o.get_order_status_display(), f"{o.day:%d %b}", o.customer.name) for o in t],
               note="Delayed = not packed within 2 days, or shipped but not delivered within 5 days.") if t else rep("No orders are delayed.")


def _olist(os, title):
    return rep(title, cols=["Order", "Status", "Customer", "Total"], rows=[(o.reference_code, o.get_order_status_display(), o.customer.name, inr(o.total_amount)) for o in os[:15]]) if os else rep(title.replace(":", "") + " - none.")


def todays_orders(b):
    return _olist([o for o in b.orders if o.day == b.today], "Today's new orders:")


def top_order_customers(b):
    t = sorted(_cust(b), key=lambda c: (-c.n, -c.spend))[:5]
    return rep("Customers with the most orders:", cols=["Customer", "Orders"], rows=[(c.c.name or c.c.phone, c.n) for c in t]) if t else empty("orders")


def avg_order_value(b):
    return rep(f"Average order value is {inr(b.revenue / len(b.live))}.", [("AOV", inr(b.revenue / len(b.live)))]) if b.live else empty("orders")


def week_orders(b):
    return _olist([o for o in b.orders if (b.today - o.day).days < 7], "Orders placed in the last 7 days:")


# ------------------------------------------------------------------ PROFIT
def total_profit(b):
    return rep(f"Total business profit is {inr(b.profit)} on {inr(b.revenue)} revenue.", [("Profit", inr(b.profit)), ("Revenue", inr(b.revenue)), ("Cost of goods", inr(b.cogs))],
               note="Set each product's cost price in Catalog for exact profit." if not b.cogs else "") if b.live else empty("sales")


def _loss_products(b):
    return [s for s in b.prod_stats() if s.qty and s.profit < 0]


def total_loss(b):
    t = _loss_products(b)
    v = -sum(s.profit for s in t)
    return rep(f"Total loss on loss-making products is {inr(v)}." if t else "There is no loss: every product sold at a profit.", [("Loss", inr(v)), ("Products at a loss", len(t))])


def profit_margin(b):
    return rep(f"Overall profit margin is {pct(b.profit, b.revenue)}%.", [("Margin", f"{pct(b.profit, b.revenue)}%")]) if b.revenue else empty("sales")


def cogs(b):
    return rep(f"Total cost of goods sold is {inr(b.cogs)}.", [("COGS", inr(b.cogs))])


def category_margin(b):
    r, c = b.by(lambda l: l.cat), b.by(lambda l: l.cat, "cost")
    t = sorted(((k, pct(r[k] - c[k], r[k])) for k in r), key=lambda x: -x[1])
    return rep(f"{t[0][0]} has the highest profit margin ({t[0][1]}%).", cols=["Category", "Margin"], rows=[(k, f"{v}%") for k, v in t], bars=t) if t else empty("sales")


def loss_products(b):
    t = _loss_products(b)
    return rep(f"{len(t)} products are operating at a loss.", cols=["Product", "Revenue", "Loss"], rows=[(s.p.name, inr(s.rev), inr(-s.profit)) for s in t]) if t else rep("No product is operating at a loss.")


def profit_trend(b):
    m = b.monthly(lambda l: l.rev - l.cost)
    return rep("Monthly profit trend:", bars=list(m.items()), cols=["Month", "Profit"], rows=[(k, inr(v)) for k, v in m.items()]) if m else empty("sales")


def brand_profit(b):
    d = b.by(lambda l: l.brand, lambda l: l.rev - l.cost)
    t = top(d, 5)
    return rep(f"{t[0][0]} contributes the most profit ({inr(t[0][1])}).", cols=["Brand", "Profit"], rows=[(k, inr(v)) for k, v in t]) if t else empty("sales")


def rev_profit_ratio(b):
    return rep(f"For every ₹100 of revenue, ₹{round(100 * b.profit / b.revenue, 1) if b.revenue else 0} is profit (ratio {round(b.revenue / b.profit, 2) if b.profit > 0 else 'n/a'} : 1).",
               [("Revenue", inr(b.revenue)), ("Profit", inr(b.profit))]) if b.revenue else empty("sales")


def cat_rev_profit(b):
    r, c = b.by(lambda l: l.cat), b.by(lambda l: l.cat, "cost")
    return rep("Revenue and profit by category:", cols=["Category", "Revenue", "Profit"], rows=[(k, inr(r[k]), inr(r[k] - c[k])) for k in r], bars=[(k, r[k] - c[k]) for k in r]) if r else empty("sales")


# ------------------------------------------------------------------ RETURNS
def _returns():
    return list(ReturnRequest.objects.select_related("order", "order_item__variant__product__category__parent"))


def returned_orders(b):
    r = [x for x in _returns() if x.request_type == "return"]
    return rep(f"{len({x.order_id for x in r})} orders have returns ({len(r)} return requests).", [("Return requests", len(r)), ("Exchanges", len(_returns()) - len(r))])


def return_rate(b):
    r = len({x.order_id for x in _returns() if x.request_type == "return"})
    return rep(f"The return rate is {pct(r, len(b.live))}% of orders.", [("Return rate", f"{pct(r, len(b.live))}%"), ("Orders with a return", r)])


def product_return_rate(b):
    sold = b.by(lambda l: l.p.name, "qty")
    c = Counter(x.order_item.variant.product.name for x in _returns() if x.request_type == "return")
    t = sorted(((k, v, pct(v, sold.get(k, 0))) for k, v in c.items()), key=lambda x: -x[2])
    return rep(f"{t[0][0]} has the highest return rate ({t[0][2]}%).", cols=["Product", "Returns", "Rate"], rows=[(a, n, f"{r}%") for a, n, r in t[:6]]) if t else rep("There are no returns yet.")


def return_reasons(b):
    c = Counter(x.reason.strip().lower().capitalize() for x in _returns())
    return rep(f"Most common return reason: {c.most_common(1)[0][0]}.", cols=["Reason", "Count"], rows=c.most_common(8)) if c else rep("There are no returns yet.")


def _refund(x):
    return float(x.order_item.unit_price * x.order_item.quantity)


def refund_amount(b):
    r = [x for x in _returns() if x.request_type == "return"]
    done = sum(_refund(x) for x in r if x.status == "completed")
    pend = sum(_refund(x) for x in r if x.status in ("requested", "approved"))
    return rep(f"Refunds paid so far: {inr(done)}; pending: {inr(pend)}.", [("Refunded", inr(done)), ("Pending", inr(pend))])


def pending_refunds(b):
    r = [x for x in _returns() if x.request_type == "return" and x.status in ("requested", "approved")]
    return rep(f"{len(r)} refunds are pending.", cols=["Return", "Order", "Item", "Amount", "Status"], rows=[(x.reference_code, x.order.reference_code, x.order_item.variant.product.name, inr(_refund(x)), x.get_status_display()) for x in r]) if r else rep("No refunds are pending.")


def category_returns(b):
    c = Counter(x.order_item.variant.product.category.top_level.name + " · " + x.order_item.variant.product.category.name for x in _returns() if x.request_type == "return")
    return rep(f"{c.most_common(1)[0][0]} has the most returns ({c.most_common(1)[0][1]}).", cols=["Category", "Returns"], rows=c.most_common(6)) if c else rep("There are no returns yet.")


def size_returns(b):
    sold = b.by(lambda l: l.size, "qty")
    c = Counter(x.order_item.variant.size for x in _returns() if x.request_type == "return")
    t = sorted(((k, v, pct(v, sold.get(k, 0))) for k, v in c.items()), key=lambda x: -x[2])
    return rep(f"Size {t[0][0]} has the highest return rate ({t[0][2]}%).", cols=["Size", "Returns", "Rate"], rows=[(a, n, f"{r}%") for a, n, r in t]) if t else rep("There are no returns yet.")


def exchanged(b):
    n = len([x for x in _returns() if x.request_type == "exchange"])
    return rep(f"{n} orders were exchanged (exchange requests).", [("Exchanges", n)])


def return_trend(b):
    c = Counter(timezone.localtime(x.created_at).strftime("%Y-%m") for x in _returns() if x.request_type == "return")
    return rep("Monthly return trend:", cols=["Month", "Returns"], rows=sorted(c.items()), bars=sorted(c.items())) if c else rep("There are no returns yet.")


# ------------------------------------------------------------------ MARKETING
def _disc(b):
    return [o for o in b.live if o.campaign_id or o.discount_amount]


def top_campaign(b):
    d = defaultdict(lambda: [0, 0.0])
    for o in _disc(b):
        k = o.campaign.name if o.campaign else "Other discounts"
        d[k][0] += 1; d[k][1] += float(o.total_amount)
    t = sorted(d.items(), key=lambda kv: -kv[1][1])
    return rep(f"{t[0][0]} generated the highest sales ({inr(t[0][1][1])}).", cols=["Campaign", "Orders", "Sales"], rows=[(k, v[0], inr(v[1])) for k, v in t]) if t else rep("No discount campaign has been used yet.")


def discount_revenue(b):
    o = _disc(b)
    return rep(f"{inr(sum(float(x.total_amount) for x in o))} revenue came from {len(o)} discounted orders ({pct(len(o), len(b.live))}% of orders).", [("Discounted revenue", inr(sum(float(x.total_amount) for x in o))), ("Orders", len(o))]) if o else rep("No discounted orders yet.")


def offer_products(b):
    c = Counter()
    for l in b.L:
        if l.o.campaign_id or l.o.discount_amount:
            c[l.p.name] += l.qty
    return rep("Products most bought during offers:", cols=["Product", "Units"], rows=c.most_common(5), bars=c.most_common(5)) if c else rep("No discounted orders yet.")


def total_discount(b):
    v = sum(float(o.discount_amount) for o in b.live)
    return rep(f"Total discount given is {inr(v)}.", [("Discount given", inr(v)), ("Discounted orders", len(_disc(b)))])


def top_coupon(b):
    c = Counter(o.campaign.code for o in b.live if o.campaign)
    return rep(f"Coupon {c.most_common(1)[0][0]} is used the most ({c.most_common(1)[0][1]} orders).", cols=["Coupon", "Orders"], rows=c.most_common(6)) if c else rep("No coupon has been used yet.")


def _grp(b, orders):
    n = len(orders)
    units = sum(l.qty for l in b.L if l.o in orders)
    rev = sum(float(o.total_amount) for o in orders)
    return n, (round(units / n, 2) if n else 0), (rev / n if n else 0)


def discount_effect(b):
    d, f = _disc(b), [o for o in b.live if o not in _disc(b)]
    (dn, du, da), (fn, fu, fa) = _grp(b, d), _grp(b, f)
    return rep("Discounted orders carry " + ("more" if du > fu else "similar or fewer") + f" items per order ({du} vs {fu}).",
               cols=["", "Orders", "Items / order", "Avg order value"], rows=[("With discount", dn, du, inr(da)), ("Full price", fn, fu, inr(fa))],
               note="This compares order size only; it cannot prove the discount caused extra sales.") if d else rep("No discounted orders yet, so there is nothing to compare.")


def campaign_conversion(b):
    return rep("Conversion needs visitor tracking, which the store does not record. Here are orders per campaign instead:",
               cols=["Campaign", "Code", "Orders"], rows=[(c.name, c.code, c.orders.exclude(order_status="cancelled").count()) for c in Campaign.objects.all()]) if Campaign.objects.exists() else rep("No campaigns exist yet. Create one in the Offers page.")


def discount_profit(b):
    d = [o for o in _disc(b)]
    lost = sum(float(o.discount_amount) for o in d)
    pd = sum(l.rev - l.cost for l in b.L if l.o in d)
    rd = sum(l.rev for l in b.L if l.o in d)
    pf = b.profit - pd
    rf = b.revenue - rd
    return rep(f"Discounts cost {inr(lost)}; margin is {pct(pd, rd)}% on discounted orders vs {pct(pf, rf)}% at full price.",
               [("Discount given", inr(lost)), ("Margin (discounted)", f"{pct(pd, rd)}%"), ("Margin (full price)", f"{pct(pf, rf)}%")]) if d else rep("No discounted orders yet.")


# ------------------------------------------------------------------ FEEDBACK
def _reviews():
    return list(ProductReview.objects.select_related("product"))


def avg_rating(b):
    r = _reviews()
    return rep(f"The average product rating is {round(sum(x.rating for x in r) / len(r), 2)} / 5 from {len(r)} reviews.", [("Average", round(sum(x.rating for x in r) / len(r), 2)), ("Reviews", len(r))]) if r else empty("reviews")


def _by_prod(b):
    return sorted([s for s in b.prod_stats() if s.ratings], key=lambda s: -sum(s.ratings) / len(s.ratings))


def top_rated(b):
    t = _by_prod(b)[:5]
    return rep(f"{t[0].p.name} has the highest rating ({round(sum(t[0].ratings) / len(t[0].ratings), 1)}).", cols=["Product", "Rating", "Reviews"], rows=[(s.p.name, round(sum(s.ratings) / len(s.ratings), 1), len(s.ratings)) for s in t]) if t else empty("reviews")


def lowest_rated(b):
    t = _by_prod(b)[::-1][:5]
    return rep(f"{t[0].p.name} has the lowest rating ({round(sum(t[0].ratings) / len(t[0].ratings), 1)}).", cols=["Product", "Rating", "Reviews"], rows=[(s.p.name, round(sum(s.ratings) / len(s.ratings), 1), len(s.ratings)) for s in t]) if t else empty("reviews")


BUCKETS = {"Size / fit": ("size", "fit", "tight", "loose", "small", "large"), "Quality / fabric": ("quality", "fabric", "stitch", "tear", "thin", "shrink", "faded", "colour fade"),
           "Delivery": ("deliver", "late", "delay", "courier", "packag"), "Colour / look": ("colour", "color", "different", "photo", "picture")}


def complaints(b):
    bad = [r for r in _reviews() if r.rating <= 2]
    c = Counter(k for r in bad for k, w in BUCKETS.items() if any(x in r.comment.lower() for x in w))
    if not bad:
        return rep("There are no low-rated reviews, so no complaints.")
    return rep(f"{len(bad)} reviews rate 2 stars or below. Top complaint: {c.most_common(1)[0][0] if c else 'various'}.", cols=["Product", "Rating", "Comment"], rows=[(r.product.name, r.rating, r.comment) for r in bad[:8]],
               bars=c.most_common())


def quality_opinion(b):
    r = [x for x in _reviews() if any(w in x.comment.lower() for w in ("quality", "fabric", "stitch", "material", "soft", "cotton", "linen"))]
    return rep(f"{len(r)} reviews mention quality; they average {round(sum(x.rating for x in r) / len(r), 1)} / 5.", cols=["Product", "Rating", "Comment"], rows=[(x.product.name, x.rating, x.comment) for x in r[:6]]) if r else rep("No reviews mention quality yet.")


def negative_products(b):
    t = [s for s in _by_prod(b) if min(s.ratings) <= 2 or sum(s.ratings) / len(s.ratings) < 3.5]
    return rep(f"{len(t)} products received negative feedback.", cols=["Product", "Avg rating", "Lowest"], rows=[(s.p.name, round(sum(s.ratings) / len(s.ratings), 1), min(s.ratings)) for s in t]) if t else rep("No product has negative feedback.")


def satisfaction(b):
    r = _reviews()
    return rep(f"Customer satisfaction rate is {pct(len([x for x in r if x.rating >= 4]), len(r))}% (4-5 star reviews).", [("Satisfied", f"{pct(len([x for x in r if x.rating >= 4]), len(r))}%"), ("Reviews", len(r))]) if r else empty("reviews")


CHAT_TOPICS = {"Size / fit": ("size", "fit"), "Delivery": ("deliver", "shipping", "days"), "Returns / exchange": ("return", "exchange", "refund"), "Order tracking": ("track", "order status", "where is"),
               "Price / offers": ("price", "discount", "offer", "cheap"), "Payment / COD": ("payment", "cod", "cash")}


def frequent_questions(b):
    m = [x.message.lower() for x in ChatMessage.objects.filter(sender="user", conversation__state__admin__isnull=True)]
    c = Counter(k for t in m for k, w in CHAT_TOPICS.items() if any(x in t for x in w))
    return rep("Most common customer chat topics:", cols=["Topic", "Mentions"], rows=c.most_common(), bars=c.most_common()) if c else rep("No customer chat messages yet.")


# ------------------------------------------------------------------ BUSINESS
def _cat_table(b):
    r, c = b.by(lambda l: l.cat), b.by(lambda l: l.cat, "cost")
    rets = Counter(x.order_item.variant.product.category.top_level.name for x in _returns() if x.request_type == "return")
    sold = b.by(lambda l: l.cat, "qty")
    return [(k, r[k], pct(r[k] - c[k], r[k]), pct(rets.get(k, 0), sold[k])) for k in r]


def performance(b):
    this, same, _ = _compare(b)
    g = f"{pct(this - same, same)}%" if same else "n/a"
    verdict = "Profitable" if b.profit > 0 else "Not yet profitable"
    return rep(f"{verdict}: {inr(b.revenue)} revenue and {inr(b.profit)} profit from {len(b.live)} orders; growth vs last month {g}.",
               [("Revenue", inr(b.revenue)), ("Profit", inr(b.profit)), ("Margin", f"{pct(b.profit, b.revenue)}%"), ("Orders", len(b.live)), ("Growth (month)", g)],
               bars=list(b.monthly().items())) if b.live else empty("sales")


def top5_profitable(b):
    return top_profit_product(b)


def category_improve(b):
    t = sorted(_cat_table(b), key=lambda x: (x[2], -x[3]))
    return rep(f"{t[0][0]} needs the most improvement (lowest margin {t[0][2]}%).", cols=["Category", "Revenue", "Margin", "Return rate"], rows=[(k, inr(r), f"{m}%", f"{rr}%") for k, r, m, rr in t]) if t else empty("sales")


def decline_reasons(b):
    this, same, _ = _compare(b)
    if not same or this >= same:
        return rep("Sales are not declining compared with the same days last month." if same else "There is no earlier month to compare with.")
    a, p = b.month_start(), b.month_start(1)
    n1 = len([o for o in b.live if o.day >= a]); n0 = len([o for o in b.live if p <= o.day < p.replace(day=min(b.today.day, 28)) + timedelta(days=1)])
    out = len([v for v in b.variants() if v.stock_quantity == 0])
    cx = len([o for o in b.orders if o.order_status == "cancelled" and o.day >= a])
    why = [f"Revenue is down {pct(same - this, same)}% ({inr(this)} vs {inr(same)}).", f"Orders: {n1} now vs {n0} in the same days last month.", f"{out} variants are out of stock (lost sales).", f"{cx} orders cancelled this month."]
    return rep("Possible reasons for declining sales:", cols=["Signal"], rows=[(x,) for x in why])


def promote(b):
    s = [x for x in b.prod_stats() if x.stock >= 8]
    t = sorted(s, key=lambda x: (x.qty, -pct(x.profit, x.rev)))[:5]
    return rep("Promote these: well stocked but selling slowly.", cols=["Product", "Stock", "Units sold", "Margin"], rows=[(x.p.name, x.stock, x.qty, f"{pct(x.profit, x.rev)}%") for x in t]) if t else rep("Nothing stands out to promote right now.")


def discontinue(b):
    cut = b.today - timedelta(days=60)
    t = [x for x in b.prod_stats() if (not x.last or x.last < cut) and (x.qty <= 1 or x.profit <= 0 or (x.ratings and sum(x.ratings) / len(x.ratings) < 3))]
    return rep(f"{len(t)} products are candidates to discontinue (no sales in 60 days and weak profit or ratings).", cols=["Product", "Units sold", "Profit"], rows=[(x.p.name, x.qty, inr(x.profit)) for x in t]) if t else rep("No product clearly needs discontinuing.")


def overall_growth(b):
    m = b.monthly()
    k = list(m.items())
    if len(k) < 2:
        return rep("There is not enough history to measure growth.")
    g = pct(k[-1][1] - k[-2][1], k[-2][1])
    return rep(f"Latest month vs the month before: {g}%.", bars=k, cols=["Month", "Revenue"], rows=[(a, inr(v)) for a, v in k])


def problems(b):
    v = b.variants()
    flags = []
    out = len([x for x in v if x.stock_quantity == 0])
    low = len([x for x in v if 0 < x.stock_quantity <= LOW])
    dl = len([o for o in b.orders if o.order_status in ("placed", "packed") and (b.today - o.day).days > 2])
    pr = len([x for x in _returns() if x.status in ("requested", "approved")])
    lp = len(_loss_products(b))
    ho = HandoffRequest.objects.filter(status="open").count()
    for n, t in ((out, "variants out of stock"), (low, "variants low on stock"), (dl, "orders waiting more than 2 days to ship"), (pr, "returns/refunds waiting for action"), (lp, "products selling at a loss"), (ho, "open staff handoff requests")):
        if n:
            flags.append((t, n))
    return rep(f"{len(flags)} issues need attention." if flags else "No major problems found.", cols=["Issue", "Count"], rows=flags) if flags else rep("No major problems found.")


def strongest(b):
    if not b.live:
        return empty("sales")
    rows = [("Top product", top5_products(b)["table"]["rows"][0][0]), ("Top category", top(b.by(lambda l: f"{l.cat} · {l.sub}"), 1)[0][0]),
            ("Best brand", top(b.by(lambda l: l.brand), 1)[0][0]), ("Best month", max(b.monthly().items(), key=lambda kv: kv[1])[0]), ("Top city", top(b.by(lambda l: l.cust.city or "Unknown"), 1)[0][0])]
    return rep("Your strongest areas:", cols=["Area", "Leader"], rows=rows)


def full_summary(b):
    p, s = performance(b), strongest(b)
    pr = problems(b)
    if not b.live:
        return empty("sales")
    return rep(p["headline"], kpis=[(k["label"], k["value"]) for k in p["kpis"]], cols=["Strongest areas", ""] , rows=s["table"]["rows"] + [("Needs attention", pr["headline"])], bars=[(x["label"], x["value"]) for x in p["bars"]])


# ------------------------------------------------------------------ registry
# (topic id, function, the owner's question). The question text is also used by the offline chatbot to understand what was asked.
_T = {
    "sales": [
        ("total_revenue", total_revenue, "What is the total sales revenue?"), ("today_sales", today_sales, "What are today's total sales?"),
        ("month_sales", month_sales, "What is the total sales for this month?"), ("best_month", best_month, "Which month had the highest sales?"),
        ("best_day", best_day, "Which day had the highest sales?"), ("avg_daily", avg_daily, "What is the average daily revenue?"),
        ("orders_today", orders_today, "How many orders were placed today?"), ("completed_orders", completed_orders, "What is the total number of completed orders?"),
        ("payment_methods", payment_methods, "Which payment method is most commonly used?"), ("month_compare", month_compare, "Compare this month's sales with last month's sales."),
        ("growth", growth, "What is the sales growth percentage?"), ("best_season", best_season, "Which season generates the highest sales?")],
    "product": [
        ("top_product", top_product, "Which product has the highest sales?"), ("lowest_product", lowest_product, "Which product has the lowest sales?"),
        ("top5_products", top5_products, "What are the top 5 best-selling products?"), ("top_category", top_category, "Which clothing category generates the highest revenue?"),
        ("top_profit_product", top_profit_product, "Which product has the highest profit?"), ("lowest_profit_product", lowest_profit_product, "Which product has the lowest profit?"),
        ("not_selling", not_selling, "Which products are not selling?"), ("best_brand", best_brand, "Which brand is performing best?"),
        ("popular_size", popular_size, "Which size is most popular?"), ("popular_colour", popular_colour, "Which colour is most preferred by customers?"),
        ("total_products", total_products, "What are the total products available?"), ("most_reviewed", most_reviewed, "Which products have received the most reviews?")],
    "inventory": [
        ("total_stock", total_stock, "What is the total available stock?"), ("out_of_stock", out_of_stock, "Which products are out of stock?"),
        ("low_stock", low_stock, "Which products have low stock?"), ("need_restock", need_restock, "Which products need restocking?"),
        ("stock_value", stock_value, "What is the stock value?"), ("top_inventory_category", top_inventory_category, "Which category has the highest inventory?"),
        ("excess_inventory", excess_inventory, "Which products have excess inventory?"), ("size_availability", size_availability, "How many products are available in each size?"),
        ("old_stock", old_stock, "Which products have been in stock for a long time?"), ("stock_availability", stock_availability, "What is the current stock availability?")],
    "customer": [
        ("total_customers", total_customers, "How many total customers are registered?"), ("new_customers_month", new_customers_month, "How many new customers joined this month?"),
        ("top10_customers", top10_customers, "Who are the top 10 customers by spending?"), ("frequent_customer", frequent_customer, "Who is the most frequent customer?"),
        ("inactive_customers", inactive_customers, "Which customers have not purchased recently?"), ("avg_customer_spend", avg_customer_spend, "What is the average customer spending?"),
        ("retention", retention, "What is the customer retention rate?"), ("repeat_customers", repeat_customers, "How many repeat customers do we have?"),
        ("top_age_group", top_age_group, "Which age group purchases the most?"), ("top_location", top_location, "Which location generates the highest sales?"),
        ("clv", clv, "What is the customer lifetime value?")],
    "order": [
        ("pending_orders", pending_orders, "How many orders are pending?"), ("delivered_orders", delivered_orders, "How many orders are delivered?"),
        ("cancelled_orders", cancelled_orders, "How many orders are cancelled?"), ("processing_orders", processing_orders, "How many orders are currently processing?"),
        ("total_order_value", total_order_value, "What is the total order value?"), ("delayed_orders", delayed_orders, "Which orders are delayed?"),
        ("todays_orders", todays_orders, "What are today's new orders?"), ("top_order_customers", top_order_customers, "Which customers have placed the most orders?"),
        ("avg_order_value", avg_order_value, "What is the average order value?"), ("week_orders", week_orders, "Show all orders placed this week.")],
    "profit": [
        ("total_profit", total_profit, "What is the total business profit?"), ("total_loss", total_loss, "What is the total business loss?"),
        ("profit_margin", profit_margin, "What is the overall profit margin?"), ("top_profit", top_profit_product, "Which product generates the highest profit?"),
        ("lowest_profit", lowest_profit_product, "Which product generates the lowest profit?"), ("category_margin", category_margin, "Which category has the highest profit margin?"),
        ("cogs", cogs, "What is the total cost of goods sold?"), ("loss_products", loss_products, "Which products are operating at a loss?"),
        ("profit_trend", profit_trend, "What is the monthly profit trend?"), ("brand_profit", brand_profit, "Which brand contributes the most profit?"),
        ("rev_profit_ratio", rev_profit_ratio, "What is the revenue-to-profit ratio?"), ("cat_rev_profit", cat_rev_profit, "Compare revenue and profit by category.")],
    "returns": [
        ("returned_orders", returned_orders, "What is the total number of returned orders?"), ("return_rate", return_rate, "What is the return rate?"),
        ("product_return_rate", product_return_rate, "Which product has the highest return rate?"), ("return_reasons", return_reasons, "What are the most common reasons for returns?"),
        ("refund_amount", refund_amount, "What is the total refund amount?"), ("pending_refunds", pending_refunds, "How many refunds are pending?"),
        ("category_returns", category_returns, "Which clothing category has the most returns?"), ("size_returns", size_returns, "Which size has the highest return rate?"),
        ("exchanged", exchanged, "How many orders were exchanged?"), ("return_trend", return_trend, "What is the monthly return trend?")],
    "marketing": [
        ("top_campaign", top_campaign, "Which discount campaign generated the highest sales?"), ("discount_revenue", discount_revenue, "How much revenue was generated through discounts?"),
        ("offer_products", offer_products, "Which products are frequently purchased during offers?"), ("total_discount", total_discount, "What is the total discount amount?"),
        ("top_coupon", top_coupon, "Which coupon code is used the most?"), ("discount_effect", discount_effect, "Do discounts increase product sales?"),
        ("campaign_conversion", campaign_conversion, "Which marketing campaign has the highest conversion?"), ("discount_profit", discount_profit, "What is the impact of discounts on profit?")],
    "feedback": [
        ("avg_rating", avg_rating, "What is the average product rating?"), ("top_rated", top_rated, "Which product has the highest rating?"),
        ("lowest_rated", lowest_rated, "Which product has the lowest rating?"), ("complaints", complaints, "What are the most common customer complaints?"),
        ("quality_opinion", quality_opinion, "What do customers think about product quality?"), ("negative_products", negative_products, "Which products receive negative feedback?"),
        ("satisfaction", satisfaction, "What is the customer satisfaction rate?"), ("frequent_questions", frequent_questions, "What are the most frequently asked customer questions?")],
    "business": [
        ("performance", performance, "How is my clothing business performing?"), ("top5_profitable", top5_profitable, "What are the top 5 profitable products?"),
        ("category_improve", category_improve, "Which category needs improvement?"), ("decline_reasons", decline_reasons, "What are the major reasons for declining sales?"),
        ("promote", promote, "Which products should I promote?"), ("discontinue", discontinue, "Which products should I discontinue?"),
        ("overall_growth", overall_growth, "What is the overall business growth?"), ("problems", problems, "What are the major business problems?"),
        ("strongest", strongest, "What are the business's strongest-performing areas?"), ("full_summary", full_summary, "Give me a complete business performance summary.")],
}
TOPICS = {cat: {tid: (fn, q) for tid, fn, q in rows} for cat, rows in _T.items()}


def run(category, topic):
    """Run one topic -> report dict (raises KeyError for an unknown topic)."""
    return TOPICS[category][topic][0](Biz())


def dashboard():
    """Numbers for the Dashboard page and the chatbot's 'show dashboard' card."""
    b = Biz()
    v = b.variants()
    a = b.month_start()
    last30 = [(b.today - timedelta(days=i)) for i in range(29, -1, -1)]
    daily = b.by(lambda l: l.day)
    return {
        "revenue": round(b.revenue), "profit": round(b.profit), "orders": len(b.live),
        "today_sales": round(sum(float(o.total_amount) for o in b.live if o.day == b.today)),
        "month_sales": round(b.rev_between(a, b.today)),
        "units_in_stock": sum(x.stock_quantity for x in v), "low_stock": len([x for x in v if 0 < x.stock_quantity <= LOW]),
        "out_of_stock": len([x for x in v if x.stock_quantity == 0]),
        "pending_orders": len([o for o in b.orders if o.order_status in ("placed", "packed")]),
        "open_returns": ReturnRequest.objects.filter(status__in=["requested", "approved"]).count(),
        "daily": [{"day": f"{d:%d %b}", "revenue": round(daily.get(d, 0))} for d in last30],
        "categories": [{"label": k, "value": round(x)} for k, x in top(b.by(lambda l: l.cat), 5)],
        "average_order_value": round(b.revenue / len(b.live), 2) if b.live else 0,
        "profit_margin": round((b.profit / b.revenue) * 100, 1) if b.revenue else 0,
        "best_sellers": [{"name": x.p.name, "units": x.qty, "revenue": round(x.rev)} for x in
                         sorted(b.prod_stats(), key=lambda x: (-x.qty, x.p.name))[:5] if x.qty > 0],
    }
