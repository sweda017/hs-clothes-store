"""Store facts that are the same for every customer (edit these for your real shop)."""

STORE = {
    "name": "HS Clothes Store",
    "city": "Chennai",
    "address": "42 Usman Road, T. Nagar, Chennai, Tamil Nadu 600017",
    "phone": "+91 44 4000 0000",
    "email": "hello@hsclothes.example",
    "hours": "10 AM – 8 PM IST, every day",
    "currency": "INR",
    "ships_from": "Chennai",
}

COLOUR_HEX = {
    "black": "#1F1D20", "indigo": "#27416B", "crimson": "#9F1239", "olive": "#4F5D3B",
    "ivory": "#EDE6D3", "white": "#F4F1EA", "grey": "#8A8D91", "beige": "#C8B08A",
    "mustard": "#D9A21B", "navy": "#1B2A49", "yellow": "#F2C230", "teal": "#1F6F6B",
}

# What a shopper might type  ->  colour names stored in the database
COLOUR_GROUPS = {
    "black": ["black"],
    "blue": ["indigo", "navy", "blue"],
    "indigo": ["indigo"],
    "navy": ["navy"],
    "denim": ["indigo"],
    "red": ["crimson", "red", "maroon"],
    "crimson": ["crimson"],
    "green": ["olive", "green", "teal"],
    "olive": ["olive"],
    "white": ["white", "ivory", "cream"],
    "ivory": ["ivory"],
    "cream": ["ivory", "cream"],
    "grey": ["grey", "gray"],
    "gray": ["grey", "gray"],
    "beige": ["beige", "khaki"],
    "khaki": ["beige", "khaki"],
    "yellow": ["yellow", "mustard"],
    "mustard": ["mustard"],
    "teal": ["teal"],
}

CATEGORY_ALIASES = {
    "men": "Men", "man": "Men", "mens": "Men", "men's": "Men", "male": "Men",
    "gents": "Men", "boys": "Kids", "boy": "Kids", "guys": "Men",
    "women": "Women", "woman": "Women", "womens": "Women", "women's": "Women",
    "ladies": "Women", "lady": "Women", "female": "Women", "girls": "Kids", "girl": "Kids",
    "kids": "Kids", "kid": "Kids", "children": "Kids", "child": "Kids", "baby": "Kids",
    "toddler": "Kids",
}

RETURN_POLICY = {
    "window_days": 14,
    "title": "14-day returns & size exchanges",
    "points": [
        "Free size exchanges and returns within 14 days of delivery.",
        "Garments must be unworn and unwashed, with the original HS Clothes Store tags attached.",
        "Doorstep pickup is arranged within 48 hours; refunds are processed in 3–5 business days.",
        "To start a request we need your order code plus the phone number or email used at checkout.",
    ],
}
