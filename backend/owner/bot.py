"""Rule-based owner assistant: actions first, then questions."""
import re
from collections import Counter, defaultdict
from datetime import timedelta
from django.utils import timezone
from clothing.models import Product, ProductVariant, Customer, ClothingCategory, Brand, ChatMessage
from .models import Cost, Order, Item, Return, Review

R = lambda v: f"₹{v:,.0f}"
pct = lambda a, b: f"{100*a/b:.1f}%" if b else "n/a"
lst = lambda rows: "\n".join(f"• {x}" for x in rows) or "No data yet."
day = lambda d: timezone.localtime(d).date()
SEASON = {12:"Winter",1:"Winter",2:"Winter",3:"Summer",4:"Summer",5:"Summer",6:"Monsoon",7:"Monsoon",8:"Monsoon",9:"Monsoon",10:"Festive",11:"Festive"}
total = lambda rows: sum(i.qty*i.price for i in rows) - sum(i.order.discount/i.order.items.count() for i in rows)
profit = lambda rows: total(rows) - sum(i.qty*i.cost for i in rows)
DIMS = {
 "categor": lambda i: i.variant.product.category.name, "brand": lambda i: i.variant.product.brand.name,
 "size": lambda i: i.variant.size, "colou?r": lambda i: i.variant.colour,
 "payment": lambda i: i.order.payment, "season": lambda i: SEASON[day(i.order.created).month],
 "month": lambda i: day(i.order.created).strftime("%Y-%m"), "day": lambda i: str(day(i.order.created)),
 "location|city|area": lambda i: i.order.city or "Unknown",
 "age": lambda i: f"{i.order.age//10*10}s" if i.order.age else "Unknown",
 "campaign": lambda i: i.order.campaign or "No campaign", "coupon": lambda i: i.order.coupon or "No coupon",
 "customer": lambda i: str(i.order.customer or "Guest"), "product|item": lambda i: i.variant.product.name,
}

def group(rows, key):
    g = defaultdict(list)
    for i in rows: g[key(i)].append(i)
    return g

def action(q):
    """Commands that change the shop. Returns None if q is not a command."""
    if m := re.match(r"(add|remove|set) stock (\S+) (\d+)$", q, re.I):
        verb, sku, n = m[1].lower(), m[2], int(m[3])
        v = ProductVariant.objects.filter(sku__iexact=sku).first()
        if not v: return "SKU not found."
        v.stock_quantity = n if verb == "set" else max(0, v.stock_quantity + (n if verb == "add" else -n))
        v.save(); return f"{v.sku} now has {v.stock_quantity} units."
    if m := re.match(r"set (price|cost) (\d+(?:\.\d+)?) (?:for )?(.+)", q, re.I):
        p = Product.objects.filter(name__iexact=m[3].strip()).first()
        if not p: return "Product not found. Use its exact name."
        if m[1].lower() == "price": p.price = m[2]; p.save()
        else: Cost.objects.update_or_create(product=p, defaults={"price": m[2]})
        return f"Updated {m[1].lower()} of {p.name} to ₹{m[2]}."
    if m := re.match(r"(hide|show) product (.+)", q, re.I):
        n = Product.objects.filter(name__iexact=m[2].strip()).update(is_active=m[1].lower() == "show")
        return "Done." if n else "Product not found."
    if m := re.match(r"mark order #?(\d+) (pending|processing|delivered|cancelled)", q, re.I):
        o = Order.objects.filter(pk=m[1]).first()
        if not o: return "Order not found."
        new = m[2].lower()
        if (new == "cancelled") != (o.status == "cancelled"):
            for i in o.items.all():
                v = i.variant
                v.stock_quantity = max(0, v.stock_quantity + (i.qty if new == "cancelled" else -i.qty)); v.save()
        o.status = new; o.save(); return f"Order #{o.pk} is now {new}."

def answer(q):
    if done := action(q.strip()): return done
    s = q.lower(); has = lambda p: re.search(p, s)
    now = timezone.now(); today = day(now)
    orders = list(Order.objects.select_related("customer").prefetch_related("items"))
    live = [o for o in orders if o.status != "cancelled"]
    items = list(Item.objects.exclude(order__status="cancelled").select_related("order__customer", "variant__product__category", "variant__product__brand"))
    month = lambda d: (day(d).year, day(d).month)
    prev = ((today.replace(day=1) - timedelta(1)).year, (today.replace(day=1) - timedelta(1)).month)
    cur = [i for i in items if month(i.order.created) == month(now)]
    last = [i for i in items if month(i.order.created) == prev]
    variants = list(ProductVariant.objects.select_related("product__category"))
    stock_by = lambda key: Counter({k: sum(v.stock_quantity for v in g) for k, g in group(variants, key).items()})
    show = lambda c: lst(f"{k}: {n}" for k, n in c.most_common(10))
    returns = list(Return.objects.select_related("item__variant__product__category", "item__order"))
    reviews = list(Review.objects.select_related("product"))
    rated = {k: sum(r.rating for r in g)/len(g) for k, g in group(reviews, lambda r: r.product.name).items()}
    spend = {k: total(g) for k, g in group([i for i in items if i.order.customer], DIMS["customer"]).items()}
    visits = Counter(str(o.customer) for o in live if o.customer)
    sold = {i.variant.product_id for i in items}
    unsold = [p.name for p in Product.objects.filter(is_active=True).exclude(pk__in=sold)]
    prods = group(items, DIMS["product|item"])
    ranked = sorted(prods, key=lambda k: profit(prods[k]), reverse=True)
    low_first = has(r"low|least|worst|bottom|improvement")

    if has(r"dashboard|summary|how is .*perform|performance|strongest|business problem"):
        cats = group(items, DIMS["categor"])
        best = max(cats, key=lambda k: profit(cats[k]), default="n/a"); weak = min(cats, key=lambda k: profit(cats[k]), default="n/a")
        return lst([f"Revenue: {R(total(items))}, profit: {R(profit(items))} (margin {pct(profit(items), total(items))})",
            f"This month: {R(total(cur))}; last month: {R(total(last))}",
            f"Orders: {len(orders)}; returns: {len(returns)}", f"Stock: {sum(v.stock_quantity for v in variants)} units; {sum(v.stock_quantity == 0 for v in variants)} sizes out of stock",
            f"Strongest category: {best}; needs work: {weak}", f"Products with no sales: {len(unsold)}"])
    if has(r"declin"):
        return lst([f"Revenue: {R(total(last))} last month, {R(total(cur))} this month so far", f"Units: {sum(i.qty for i in last)} → {sum(i.qty for i in cur)}",
            f"Cancelled orders: {len(orders)-len(live)}; returns: {len(returns)}", f"Out-of-stock sizes: {sum(v.stock_quantity == 0 for v in variants)}", "These are signals to check, not proven causes."])
    if has(r"promote"): return "High profit per unit and in stock:\n" + lst(sorted(prods, key=lambda k: profit(prods[k])/sum(i.qty for i in prods[k]), reverse=True)[:5])
    if has(r"discontinue|not selling|unsold"): return "No sales recorded:\n" + lst(unsold)
    if has(r"return|refund|exchange"):
        if has("reason"): return show(Counter(r.reason for r in returns))
        if has("pending"): return f"Pending refunds: {sum(not r.refunded and not r.exchange for r in returns)}"
        if has("amount"): return f"Total refunded: {R(sum(r.refund for r in returns if r.refunded))}"
        if has("exchang"): return f"Exchanges: {sum(r.exchange for r in returns)}"
        if has("month|trend"): return show(Counter(day(r.created).strftime("%Y-%m") for r in returns))
        for pat, key in DIMS.items():
            if has(pat):
                back = Counter(); n = Counter()
                for r in returns: back[key(r.item)] += r.item.qty
                for i in items: n[key(i)] += i.qty
                return lst(f"{k}: {pct(c, n[k])} ({c} units)" for k, c in sorted(back.items(), key=lambda x: -x[1]/(n[x[0]] or 1))[:5])
        ro = len({r.item.order_id for r in returns})
        return f"Returned orders: {ro}. Return rate: {pct(ro, len(live))}."
    if has(r"review|rating|feedback|complain|quality|satisf"):
        if has("most review"): return show(Counter(r.product.name for r in reviews))
        if has("satisf"): return f"Satisfaction (4★ and up): {pct(sum(r.rating >= 4 for r in reviews), len(reviews))}"
        if has("complain|negative|quality|think"):
            pick = [r for r in reviews if (r.rating <= 2 if has("complain|negative") else "quality" in r.comment.lower())]
            return lst(f"{r.product.name} ({r.rating}★): {r.comment}" for r in pick[-8:])
        if has("high|low|best|worst"): return lst(f"{k}: {v:.1f}★" for k, v in sorted(rated.items(), key=lambda x: x[1], reverse=not low_first)[:5])
        return f"Average rating: {sum(r.rating for r in reviews)/len(reviews):.1f}★" if reviews else "No reviews yet."
    if has("asked"): return show(Counter(x.message.lower() for x in ChatMessage.objects.exclude(sender__iexact="bot")))
    if has(r"stock|inventory"):
        if has("value"): return f"Stock value at cost: {R(sum(v.stock_quantity*float(getattr(getattr(v.product, 'cost', None), 'price', 0)) for v in variants))} (products with a cost set); at selling price: {R(sum(v.stock_quantity*float(v.product.price) for v in variants))}"
        if has("long"): return "Oldest products still in stock:\n" + lst(dict.fromkeys(f"{v.product.name} (added {day(v.product.created_at)})" for v in sorted(variants, key=lambda v: v.product.created_at) if v.stock_quantity)) 
        if has(r"out of|low|restock"): 
            limit = 0 if has("out of") else 5
            return lst(f"{v.sku} {v.product.name} {v.size}/{v.colour}: {v.stock_quantity}" for v in variants if v.stock_quantity <= limit)
        if has("categor"): return show(stock_by(lambda v: v.product.category.name))
        if has("excess"): return "Over 30 units:\n" + lst(f"{v.sku} {v.product.name}: {v.stock_quantity}" for v in variants if v.stock_quantity > 30)
        if has("size"): return show(stock_by(lambda v: v.size))
        return f"{sum(v.stock_quantity for v in variants)} units in stock:\n" + show(stock_by(lambda v: v.product.name))
    if has("size") and has("available"): return show(stock_by(lambda v: v.size))
    if has(r"total products|products.*available"): return f"{Product.objects.filter(is_active=True).count()} active products."
    if has("customer") or has("lifetime"):
        if has("new"): return f"New this month: {sum(month(c.created_at) == month(now) for c in Customer.objects.all())}"
        if has("registered|how many total"): return f"Registered customers: {Customer.objects.count()}"
        if has("repeat|retention"):
            n = sum(c > 1 for c in visits.values()); return f"Repeat customers: {n}. Share of buyers who came back: {pct(n, len(visits))}."
        if has("recent"): 
            recent = {str(o.customer) for o in live if o.created > now - timedelta(60)}
            return "No purchase in 60 days:\n" + lst(sorted(set(visits) - recent))
        if has("frequent|most orders"): return show(visits)
        if has("average|lifetime"): return f"Average spend per buying customer (lifetime value to date): {R(sum(spend.values())/len(spend)) if spend else 'n/a'}"
        return lst(f"{k}: {R(v)}" for k, v in sorted(spend.items(), key=lambda x: -x[1])[:10])
    if has("order"):
        for st in ("pending", "processing", "delivered", "cancelled", "completed"):
            if st[:6] in s: return f"{st.title()} orders: {sum(o.status == ('delivered' if st == 'completed' else st) for o in orders)}"
        line = lambda rows: f"{len(rows)} orders\n" + lst(f"#{o.pk} {o.customer or 'Guest'} {day(o.created)} {o.status}" for o in rows[-20:])
        if has("delay"): return "Undelivered after 5 days:\n" + line([o for o in live if o.status != "delivered" and o.created < now - timedelta(5)])
        if has("today"): return line([o for o in orders if day(o.created) == today])
        if has("week"): return line([o for o in orders if day(o.created) >= today - timedelta(today.weekday())])
        if has("average"): return f"Average order value: {R(total(items)/len(live)) if live else 'n/a'}"
        if has("value"): return f"Total order value: {R(total(items))}"
    if has("conversion"): return "Conversion needs visitor tracking, which this site doesn't record yet. Ask 'revenue by campaign' instead."
    if has("discount") and has("total|amount"): return f"Total discounts: {R(sum(o.discount for o in live))}"
    if has("discount|offer|coupon") and not has("campaign|coupon code"):
        on = [i for i in items if i.order.discount]; off = [i for i in items if not i.order.discount]
        avg = lambda r: sum(i.qty for i in r)/len({i.order_id for i in r}) if r else 0
        return (f"Discounted orders: {R(total(on))} revenue, {R(profit(on))} profit, {avg(on):.1f} units/order.\nFull price: {R(total(off))} revenue, {R(profit(off))} profit, {avg(off):.1f} units/order.\nTop products on offer:\n" + show(Counter(i.variant.product.name for i in on)))
    if has("today") and has("sales|revenue"): return f"Today's sales: {R(total([i for i in items if day(i.order.created) == today]))}"
    if has("compare|growth") and not has("categor"): return f"This month {R(total(cur))} vs last month {R(total(last))}. Growth: {pct(total(cur)-total(last), total(last))} (this month is not over)."
    if has("this month"): return f"This month's sales: {R(total(cur))}"
    if has("average daily"): 
        d = group(items, DIMS["day"]); return f"Average revenue per selling day: {R(total(items)/len(d)) if d else 'n/a'}"
    if has("cost of goods|cogs"): return f"Cost of goods sold: {R(sum(i.qty*i.cost for i in items))}"
    if has("loss"):
        bad = [f"{k}: {R(profit(g))}" for k, g in prods.items() if profit(g) < 0]
        return "Loss-making products:\n" + lst(bad) if bad else "No product is selling at a loss."
    for pat, key in DIMS.items():
        if has(pat):
            g = group(items, key)
            if has("margin"): f, fmt = (lambda r: profit(r)/(total(r) or 1)), lambda v: f"{v:.1%}"
            elif has("popular|preferred|selling|used|sold"): f, fmt = (lambda r: sum(i.qty for i in r)), lambda v: f"{v} units"
            elif has("profit"): f, fmt = profit, R
            else: f, fmt = total, R
            if has("compare"): return lst(f"{k}: revenue {R(total(r))}, profit {R(profit(r))}" for k, r in g.items())
            keys = sorted(g, reverse=True)[:12] if has("trend") else sorted(g, key=lambda k: f(g[k]), reverse=not low_first)[:5]
            return lst(f"{k}: {fmt(f(g[k]))}" for k in keys)
    if has("top .*profit"): return lst(f"{k}: {R(profit(prods[k]))}" for k in ranked[:5])
    if has("margin|ratio"): return f"Profit margin: {pct(profit(items), total(items))}. Revenue {R(total(items))} to profit {R(profit(items))}."
    if has("profit"): return f"Total gross profit: {R(profit(items))}"
    if has("sales|revenue"): return f"Total sales revenue: {R(total(items))}"
    return ("I didn't understand. Try: 'dashboard', 'low stock', 'top selling products', 'revenue by category'.\n"
            "Commands: add stock SKU 10 · set stock SKU 5 · set price 799 for NAME · set cost 400 for NAME · hide product NAME · mark order 3 delivered")
