"""Admin downloads (stocks, dashboard, sales dataset) as CSV, Excel, PDF or JSON."""
import csv
import io
import json
import re
from collections import defaultdict

from ..models import ProductVariant
from . import analytics as an

DATASETS = {"stocks": "Stocks", "dashboard": "Dashboard", "dataset": "Sales dataset"}
FORMATS = {"csv": "CSV", "xlsx": "Excel", "pdf": "PDF", "json": "JSON"}
TYPES = {"csv": "text/csv", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         "pdf": "application/pdf", "json": "application/json"}


def _safe(v):  # stop spreadsheet apps treating typed text as a formula
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v


def tables(dataset):
    """[(title, header, rows)]"""
    if dataset == "stocks":
        qs = ProductVariant.objects.select_related("product__category__parent").order_by("product__name", "id")
        return [("Stocks", ["SKU", "Product", "Category", "Size", "Colour", "Price", "Discount %", "Sale price", "Stock"],
                 [[v.sku, v.product.name, v.product.category.top_level.name, v.size, v.colour, float(v.product.price),
                   v.product.discount_percent, float(v.product.sale_price), v.stock_quantity] for v in qs])]
    biz = an.Biz()
    if dataset == "dataset":
        return [("Sales dataset", ["Order", "Date", "Category", "Type", "Product", "Size", "Payment", "Qty", "Revenue", "Cost"],
                 [[l.o.reference_code, l.day.isoformat(), l.cat, l.sub, l.p.name, l.size, l.o.payment_method.upper(),
                   l.qty, round(l.rev, 2), round(l.cost, 2)] for l in biz.L])]
    out = [("Key figures", ["Metric", "Value"], [
        ["Revenue", round(biz.revenue)], ["Gross profit", round(biz.profit)],
        ["Profit margin %", round(biz.profit / biz.revenue * 100, 1) if biz.revenue else 0],
        ["Orders", len(biz.live)], ["Units sold", sum(l.qty for l in biz.L)],
        ["Average order value", round(biz.revenue / len(biz.live)) if biz.live else 0]])]
    for title, key in (("Month", lambda l: f"{l.day:%Y-%m}"), ("Category", lambda l: l.cat), ("Product type", lambda l: f"{l.cat} {l.sub}"),
                       ("Product", lambda l: l.p.name), ("Size", lambda l: l.size), ("Payment", lambda l: l.o.payment_method.upper())):
        agg = defaultdict(lambda: [0, 0.0])
        for l in biz.L:
            agg[key(l)][0] += l.qty
            agg[key(l)][1] += l.rev
        out.append((f"By {title.lower()}", [title, "Units", "Revenue"], [[k, q, round(r)] for k, (q, r) in sorted(agg.items())]))
    return out


def build(dataset, fmt):
    data = [(t, h, [[_safe(c) for c in r] for r in rows]) for t, h, rows in tables(dataset)]
    if fmt == "json":
        return json.dumps({t: [dict(zip(h, r)) for r in rows] for t, h, rows in data}, indent=2).encode()
    if fmt == "csv":
        s = io.StringIO()
        w = csv.writer(s)
        for t, h, rows in data:
            if len(data) > 1:
                w.writerow([t])
            w.writerows([h, *rows])
            if len(data) > 1:
                w.writerow([])
        return s.getvalue().encode("utf-8-sig")
    b = io.BytesIO()
    if fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        wb.remove(wb.active)
        for t, h, rows in data:
            ws = wb.create_sheet(t)
            for r in [h, *rows]:
                ws.append(r)
            for c in ws[1]:
                c.font = Font(bold=True)
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 2 + max(len(str(c.value)) for c in col)
        wb.save(b)
    else:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
        head = getSampleStyleSheet()["Heading2"]
        story = []
        for t, h, rows in data:
            story += [Paragraph(f"HS Clothes Store - {t} (amounts in INR)", head),
                      Table([h, *rows], repeatRows=1, style=[("GRID", (0, 0), (-1, -1), .25, colors.grey),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F9DBBD")), ("FONTSIZE", (0, 0), (-1, -1), 8)])]
        SimpleDocTemplate(b, pagesize=landscape(A4), leftMargin=24, rightMargin=24).build(story)
    return b.getvalue()


def chat_reply(conv, text):
    """(reply, cards, quick_replies) for a download request, else None."""
    low = text.split("ATTACHED FILE:")[0].lower().strip()
    asked = re.search(r"\b(download|export)\b", low)
    pending = conv.state.pop("download", None)
    words = {"csv": "csv", "excel": "xlsx", "xlsx": "xlsx", "pdf": "pdf", "json": "json"}
    fmts = [f for w, f in words.items() if re.search(rf"\b{w}\b", low)]
    if re.search(r"\b(all|every) (the )?formats?\b", low):
        fmts = list(FORMATS)
    names = {"stocks": r"stocks?|inventory", "dashboard": r"dashboard|kpis?|summary", "dataset": r"data ?set|sales data|raw data"}
    sets = [k for k, rx in names.items() if re.search(rf"\b({rx})\b", low)]
    # a bare follow-up such as "PDF" or "stocks" answers the earlier question
    if pending is not None and not asked and len(low.split()) <= 4 and (fmts or sets):
        sets, fmts = sets or pending["sets"], fmts or pending["fmts"]
    elif not asked:
        if pending is not None:
            conv.save(update_fields=["state"])
        return None
    sets, fmts = list(dict.fromkeys(sets)), list(dict.fromkeys(fmts))
    cards, qr = [], []
    if not sets:
        reply, qr = "What would you like to download?", [f"Download {k}" for k in DATASETS]
    elif not fmts:
        label = " and ".join(DATASETS[s] for s in sets)
        reply = f"Which format do you want for {label}: CSV, Excel, PDF or JSON?"
        qr = [f"Download {' '.join(sets)} as {n}" for n in FORMATS.values()] + [f"Download {' '.join(sets)} in all formats"]
    else:
        reply = "Your download is ready. Click a button below."
        cards = [{"type": "download", "files": [{"dataset": s, "format": f, "label": f"Download {DATASETS[s]} ({FORMATS[f]})"} for s in sets for f in fmts]}]
    if not cards:
        conv.state["download"] = {"sets": sets, "fmts": fmts}
    conv.save(update_fields=["state"])
    return reply, cards, qr
