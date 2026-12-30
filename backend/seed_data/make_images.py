"""Generate the illustrated product images + hero used by the seed data.

Run (optional, images are already included):  pip install cairosvg && python make_images.py
Replace any generated file with a real photo of the same name (900x1200 works best) and re-run
`python manage.py seed_clothing`, or upload photos per product in the Django admin.
"""
import colorsys
from pathlib import Path

import cairosvg

OUT = Path(__file__).parent / "images"
OUT.mkdir(exist_ok=True)


def shade(hex_, f):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb(hh, max(0, min(1, l * f)), s)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def lum(hex_):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.3 * r + 0.59 * g + 0.11 * b) / 255


DEFS = """
<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F7F3EA"/><stop offset="0.8" stop-color="#EEE7D8"/><stop offset="1" stop-color="#E4DBC8"/></linearGradient>
 <radialGradient id="sh" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#3b2f1e" stop-opacity="0.32"/><stop offset="1" stop-color="#3b2f1e" stop-opacity="0"/></radialGradient>
 <pattern id="weave" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><line x1="0" y1="0" x2="0" y2="6" stroke="#000" stroke-opacity="0.07" stroke-width="1.4"/></pattern>
 <linearGradient id="light" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0.10"/><stop offset="0.5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.14"/></linearGradient>
</defs>"""


def body(d, c, extra=""):
    """A garment: base colour + weave texture + side lighting + outline."""
    edge = shade(c, 0.62)
    return (f'<path d="{d}" fill="{c}" stroke="{edge}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="url(#weave)"/><path d="{d}" fill="url(#light)"/>{extra}')


def line(d, c, w=3, op=0.55, dash=""):
    return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-opacity="{op}" stroke-linecap="round" {dash}/>'


def buttons(x, ys, c, r=7):
    return "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#0004" stroke-width="1.5"/>' for y in ys)


# ---------- garments (drawn on a 900 x 1200 canvas, shoulders near y=220) ----------
def g_dress(c, long=False, kids=False):
    hem = 1090 if long else 1010
    d = f"M360,225 L300,245 L255,335 L305,362 L345,305 L338,520 L{228 if long else 250},{hem} Q450,{hem+42} {672 if long else 650},{hem} L562,520 L555,305 L595,362 L645,335 L600,245 L540,225 Q450,290 360,225 Z"
    dk = shade(c, 0.7)
    ex = line("M338,520 Q450,540 562,520", dk, 4, .8)
    ex += f'<path d="M372,226 Q450,292 528,226 Q450,262 372,226 Z" fill="{shade(c,0.5)}" opacity=".85"/>'
    for x in (385, 430, 475, 520, 565, 335, 305):
        ex += line(f"M{338 + (x-338)*0.3},530 Q{x},{hem*0.75} {x - (450-x)*0.15 + (x-450)*0.1},{hem}", dk, 3, .35)
    ex += line("M262,335 L303,360", dk, 3, .6) + line("M638,335 L597,360", dk, 3, .6)
    if kids:
        ex += f'<path d="M450,520 l-50,-34 l22,34 l-22,34 z M450,520 l50,-34 l-22,34 l22,34 z" fill="{shade(c,1.25)}" stroke="{dk}" stroke-width="3"/><circle cx="450" cy="520" r="11" fill="{shade(c,1.25)}" stroke="{dk}" stroke-width="3"/>'
    return body(d, c, ex)


def g_kurta(c):
    d = "M375,215 Q450,248 525,215 L580,232 L672,332 L700,650 L640,660 L588,430 L596,985 L304,985 L312,430 L260,660 L200,650 L228,332 L320,232 Z"
    dk, lt = shade(c, 0.68), shade(c, 1.45)
    ex = f'<path d="M375,215 Q450,248 525,215 L520,246 Q450,282 380,246 Z" fill="{dk}" opacity=".9"/>'
    ex += line("M450,262 L450,640", dk, 4, .9) + buttons(450, (300, 380, 460, 540, 620), lt, 7)
    ex += line("M312,800 L312,985", dk, 3, .6) + line("M588,800 L588,985", dk, 3, .6)
    ex += line("M322,985 L578,985", lt, 6, .6)
    ex += line("M345,760 Q450,790 555,760", lt, 3, .35, 'stroke-dasharray="3 9"')
    return body(d, c, ex)


def g_skirt(c):
    d = "M335,300 L565,300 L592,352 L735,960 Q450,1015 165,960 L308,352 Z"
    dk, lt = shade(c, 0.68), shade(c, 1.4)
    ex = f'<rect x="333" y="288" width="234" height="48" rx="6" fill="{shade(c,0.8)}" stroke="{dk}" stroke-width="3"/>'
    ex += buttons(450, (312,), lt, 8)
    for i in range(-6, 7):
        x0, x1 = 450 + i * 17, 450 + i * 41
        ex += line(f"M{x0},352 Q{(x0+x1)/2},{660} {x1},{978 - abs(i)*3}", dk, 3, .45 if i % 2 else .25)
    return body(d, c, ex)


def g_jeans(c, denim=True):
    d = "M305,190 L595,190 L612,300 L660,1045 L522,1045 L455,430 L445,430 L378,1045 L240,1045 L288,300 Z"
    dk, lt = shade(c, 0.66), shade(c, 1.5)
    ex = f'<rect x="304" y="184" width="292" height="46" rx="5" fill="{shade(c,0.85)}" stroke="{dk}" stroke-width="3"/>'
    ex += buttons(450, (207,), "#C9A24B", 9)
    for x in (338, 395, 505, 562):
        ex += f'<rect x="{x-5}" y="178" width="10" height="58" rx="3" fill="{dk}" opacity=".7"/>'
    ex += line("M450,232 Q462,330 448,432", dk, 3.5, .85)
    ex += line("M452,232 Q476,320 462,372", dk, 3, .5, 'stroke-dasharray="7 6"')
    ex += line("M308,238 Q350,312 410,282", lt if denim else dk, 4, .8) + line("M592,238 Q550,312 490,282", lt if denim else dk, 4, .8)
    ex += line("M296,306 L252,1030", dk, 3, .4, 'stroke-dasharray="9 8"') + line("M604,306 L648,1030", dk, 3, .4, 'stroke-dasharray="9 8"')
    ex += line("M383,1030 L452,440", dk, 3, .4, 'stroke-dasharray="9 8"') + line("M517,1030 L448,440", dk, 3, .4, 'stroke-dasharray="9 8"')
    ex += line("M246,1020 L376,1020", lt, 6, .5) + line("M524,1020 L654,1020", lt, 6, .5)
    if denim:
        ex += f'<ellipse cx="330" cy="520" rx="55" ry="95" fill="{lt}" opacity=".18"/><ellipse cx="570" cy="520" rx="55" ry="95" fill="{lt}" opacity=".18"/>'
        ex += f'<ellipse cx="360" cy="800" rx="35" ry="120" fill="{lt}" opacity=".12"/><ellipse cx="540" cy="800" rx="35" ry="120" fill="{lt}" opacity=".12"/>'
    else:
        ex += line("M452,432 L452,1040", dk, 2, .25)
    return body(d, c, ex)


def g_shirt(c, overshirt=False, linen=False):
    d = "M355,215 L450,262 L545,215 L645,248 L730,650 L662,676 L598,430 L604,930 L296,930 L302,430 L238,676 L170,650 L255,248 Z"
    dk, lt = shade(c, 0.66), shade(c, 1.5)
    ex = f'<path d="M355,215 L450,264 L418,322 L328,250 Z" fill="{shade(c,1.12)}" stroke="{dk}" stroke-width="3"/>'
    ex += f'<path d="M545,215 L450,264 L482,322 L572,250 Z" fill="{shade(c,1.12)}" stroke="{dk}" stroke-width="3"/>'
    ex += line("M450,264 L450,930", dk, 4, .8) + buttons(450, (340, 430, 520, 610, 700, 790, 880), lt, 8)
    if overshirt:
        for x in (318, 508):
            ex += f'<rect x="{x}" y="430" width="76" height="86" rx="5" fill="{shade(c,0.92)}" stroke="{dk}" stroke-width="3"/><path d="M{x},430 h76 v34 l-38,16 l-38,-16 z" fill="{shade(c,0.8)}" stroke="{dk}" stroke-width="3"/>'
            ex += buttons(x + 38, (470,), lt, 6)
        ex += line("M300,860 L600,860", dk, 3, .5)
    else:
        ex += f'<rect x="505" y="435" width="72" height="80" rx="5" fill="none" stroke="{dk}" stroke-width="3" opacity=".8"/>'
    ex += line("M302,930 L598,930", lt, 5, .5)
    if linen:
        for y in range(330, 960, 38):
            ex += line(f"M308,{y} L592,{y+3}", lt, 1.6, .22)
    return body(d, c, ex)


def g_tshirt(c, graphic=None, pocket=False):
    d = "M345,230 Q450,290 555,230 L652,292 L706,424 L628,460 L592,400 L598,925 L302,925 L308,400 L272,460 L194,424 L248,292 Z"
    dk, lt = shade(c, 0.68), shade(c, 1.5)
    ex = f'<path d="M345,230 Q450,290 555,230 L548,258 Q450,322 352,258 Z" fill="{dk}" opacity=".85"/>'
    ex += line("M206,418 L270,448", dk, 3, .6) + line("M694,418 L630,448", dk, 3, .6)
    ex += line("M304,925 L596,925", lt, 5, .45)
    if graphic == "star":
        ex += f'<circle cx="450" cy="560" r="105" fill="#F3E3B5" stroke="{shade("#F3E3B5",0.6)}" stroke-width="4"/>'
        ex += '<path d="M450,480 L474,538 L536,543 L489,583 L503,644 L450,612 L397,644 L411,583 L364,543 L426,538 Z" fill="#D96B27" stroke="#8a3d0c" stroke-width="4" stroke-linejoin="round"/>'
        ex += '<text x="450" y="720" font-family="Syne, Arial, sans-serif" font-size="46" font-weight="700" text-anchor="middle" fill="#F3E3B5">LITTLE STAR</text>'
    if pocket:
        ex += f'<rect x="490" y="470" width="78" height="86" rx="6" fill="{shade(c,1.05)}" stroke="{dk}" stroke-width="3"/>'
    return body(d, c, ex)


def g_dungaree(c):
    tee = "M345,230 Q450,285 555,230 L640,290 L685,400 L612,432 L585,385 L590,640 L310,640 L315,385 L288,432 L215,400 L260,290 Z"
    cream = "#EFE7D4"
    out = body(tee, cream, line("M345,230 Q450,285 555,230", shade(cream, .6), 5, .7))
    d = "M372,236 L402,236 L412,345 L488,345 L498,236 L528,236 L542,345 L548,560 L690,640 L640,842 L538,826 L470,640 L430,640 L362,826 L260,842 L210,640 L352,560 L358,345 Z"
    dk, lt = shade(c, 0.66), shade(c, 1.5)
    ex = f'<rect x="392" y="372" width="116" height="94" rx="7" fill="{shade(c,0.92)}" stroke="{dk}" stroke-width="3"/>'
    ex += buttons(398, (352,), "#C9A24B", 12) + buttons(502, (352,), "#C9A24B", 12)
    ex += line("M450,646 L450,812", dk, 3, .6) + line("M352,560 L548,560", dk, 3, .7, 'stroke-dasharray="8 6"')
    ex += buttons(352, (590,), "#C9A24B", 9) + buttons(548, (590,), "#C9A24B", 9)
    ex += line("M262,830 L360,816", lt, 7, .5) + line("M640,830 L540,816", lt, 7, .5)
    ex += f'<ellipse cx="300" cy="700" rx="40" ry="60" fill="{lt}" opacity=".15"/>'
    return out + body(d, c, ex)


def svg_wrap(inner, w=900, h=1200, shadow_y=1120, scale=1.0, dy=0):
    cx = w / 2
    g = f'<g transform="translate({cx*(1-scale)},{dy+ (1-scale)*60}) scale({scale})">{inner}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}'
            f'<rect width="{w}" height="{h}" fill="url(#bg)"/>'
            f'<ellipse cx="{cx}" cy="{shadow_y}" rx="270" ry="34" fill="url(#sh)"/>{g}</svg>')


PRODUCTS = {
    "black_dress": None,  # real photo from the design, copied separately
    "crimson_kurta": lambda: g_kurta("#9F1239"),
    "ivory_maxi_dress": lambda: g_dress("#EDE6D3", long=True),
    "mustard_kurti": lambda: g_kurta("#D9A21B"),
    "navy_skirt": lambda: g_skirt("#1B2A49"),
    "blue_jeans": lambda: g_jeans("#27416B"),
    "olive_overshirt": lambda: g_shirt("#4F5D3B", overshirt=True),
    "white_linen_shirt": lambda: g_shirt("#F1EEE6", linen=True),
    "beige_chinos": lambda: g_jeans("#C8B08A", denim=False),
    "grey_tshirt": lambda: g_tshirt("#8A8D91", pocket=True),
    "kids_tshirt": lambda: g_tshirt("#9F1239", graphic="star"),
    "kids_dungaree": lambda: g_dungaree("#27416B"),
    "kids_frock": lambda: g_dress("#F2C230", kids=True),
}
KIDS = {"kids_tshirt": 0.94, "kids_dungaree": 0.98, "kids_frock": 0.92}


def hero():
    """Front-page image: a Chennai boutique rail with hanging garments."""
    W, H = 1200, 1100
    items = [g_kurta("#9F1239"), g_dress("#1F1D20"), g_shirt("#4F5D3B", overshirt=True), g_kurta("#D9A21B")]
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{DEFS}'
         '<defs><linearGradient id="wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F6EEDD"/><stop offset="1" stop-color="#E7D9BC"/></linearGradient>'
         '<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B98A5B"/><stop offset="1" stop-color="#8B5F3A"/></linearGradient></defs>'
         f'<rect width="{W}" height="{H}" fill="url(#wall)"/><rect y="930" width="{W}" height="170" fill="url(#floor)"/>'
         '<rect x="60" y="150" width="1080" height="12" rx="6" fill="#3a3a3a"/><rect x="60" y="150" width="1080" height="4" rx="2" fill="#777"/>'
         '<rect x="60" y="150" width="12" height="790" fill="#3a3a3a"/><rect x="1128" y="150" width="12" height="790" fill="#3a3a3a"/>')
    sc = 0.5
    for inner, c in zip(items, (215, 470, 725, 980)):
        s += (f'<path d="M{c},158 L{c},196 q14,-6 14,-20" fill="none" stroke="#666" stroke-width="5"/>'
              f'<path d="M{c-105},242 L{c},196 L{c+105},242" fill="none" stroke="#8a6a43" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
        s += f'<g transform="translate({c - 450*sc},{250 - 215*sc}) scale({sc})">{inner}</g>'
    s += ('<ellipse cx="600" cy="1010" rx="520" ry="26" fill="url(#sh)"/>'
          '<rect x="380" y="885" width="440" height="80" rx="16" fill="#FBF6EA" stroke="#1B5E42" stroke-width="4"/>'
          '<text x="600" y="937" font-family="Syne, Arial, sans-serif" font-size="32" font-weight="700" text-anchor="middle" fill="#00452D">HS Clothes · Chennai</text>'
          '</svg>')
    return s


def main():
    for name, fn in PRODUCTS.items():
        if fn is None:
            continue
        sc = KIDS.get(name, 1.0)
        svg = svg_wrap(fn(), scale=sc, dy=(1 - sc) * 160)
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f"{name}.png"), output_width=900)
        print("wrote", name)
    cairosvg.svg2png(bytestring=hero().encode(), write_to=str(OUT / "hero.png"), output_width=1200)
    print("wrote hero")


if __name__ == "__main__":
    main()
