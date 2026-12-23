"""Normalize the free-text ``merchant_type`` column into a fixed set of sectors.

The LLM-generated ledger has ~24k distinct merchant types ("dining",
"restaurant", "café", "Electricity Bill", ...). Each one is lowercased and
matched against ``RULES`` in order; the first match wins, so more specific
rules (bills, subscriptions) come before broad ones ("food", "store").
Unmatched types fall into ``other``. The rules cover ~90% of transactions.
"""

import re

# (sector key, pattern). Order matters: first match wins.
RULES: list[tuple[str, str]] = [
    ("payment", r"^payment|credit card payment"),
    (
        "utilities",
        r"bill|utilit|electric|water|internet|phone service|cable|mobile|telecom|wireless"
        r"|\brent\b|mortgage|insurance",
    ),
    ("subscription", r"subscription|streaming|membership"),
    ("coffee_shop", r"coffee|caf[eé]|\btea\b|bakery"),
    ("gas_station", r"gas station|\bgas\b|fuel|petrol"),
    ("grocery_store", r"grocer|supermarket|market"),
    ("restaurant", r"dining|restaurant|food|fast.?food|\bbar\b|\bpub\b|pizza|diner|takeout|beverage|brewery"),
    ("entertainment", r"entertain|movie|cinema|theat|concert|music|game|gaming|sport|event|museum|bowling"),
    ("travel", r"travel|hotel|airline|flight|transport|uber|lyft|taxi|parking|car rental|transit"),
    ("health", r"medical|health|pharmac|fitness|\bgym\b|doctor|dental|clinic"),
    ("retail", r"retail|shop|store|clothing|apparel|electronic|book|department|home|hardware|online"),
]

OTHER = "other"

SECTOR_LABELS: dict[str, str] = {
    "grocery_store": "Grocery",
    "restaurant": "Restaurants",
    "gas_station": "Gas stations",
    "coffee_shop": "Coffee shops",
    "retail": "Retail",
    "entertainment": "Entertainment",
    "utilities": "Utilities",
    "subscription": "Subscriptions",
    "travel": "Travel",
    "health": "Health",
    "payment": "Payments",
    OTHER: "Other",
}

_COMPILED = [(key, re.compile(pattern)) for key, pattern in RULES]


def sector_for(merchant_type: str | None) -> str:
    text = (merchant_type or "").lower()
    for key, pattern in _COMPILED:
        if pattern.search(text):
            return key
    return OTHER
