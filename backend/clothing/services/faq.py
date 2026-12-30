import re

from ..constants import STORE
from ..models import BusinessFAQ

_STOP = {"the", "a", "an", "is", "are", "do", "you", "i", "my", "can", "how", "what", "does", "to", "of", "for", "in", "your", "we"}


_EXPAND = {"cod": {"cash", "delivery"}, "upi": {"payment"}, "pay": {"payment"}, "paid": {"payment"},
           "card": {"payment"}, "courier": {"delivery"}, "shipping": {"delivery"}, "ship": {"delivery"},
           "timings": {"hours", "open"}, "timing": {"hours", "open"}, "opening": {"hours", "open"},
           "wash": {"care"}, "washing": {"care"}, "iron": {"care"}, "address": {"location", "store"},
           "shop": {"store"}, "phone": {"contact"}, "email": {"contact"}, "call": {"contact"},
           "open": {"hours", "timings"}, "close": {"hours", "timings"}, "closes": {"hours", "timings"},
           "closing": {"hours", "timings"}, "visit": {"store", "location"}, "directions": {"location", "address"},
           "nearest": {"location"}, "material": {"fabric"}, "colour": {"color"}, "colours": {"color"}}


def _words(text):
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in _STOP or len(w) < 3:
            continue
        out.add(w)
        out |= _EXPAND.get(w, set())
        if w.endswith("s"):
            out.add(w[:-1])
    return out


def search_faq(question, limit=2):
    q = _words(question)
    scored = []
    for f in BusinessFAQ.objects.filter(is_active=True):
        overlap = len(q & _words(f.question + " " + f.answer))
        if overlap:
            scored.append((overlap, f))
    scored.sort(key=lambda t: -t[0])
    return [f for _, f in scored[:limit]]


def store_info():
    return dict(STORE)
