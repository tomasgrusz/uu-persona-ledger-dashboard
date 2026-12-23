"""Infer each persona's US state from its free-text descriptions.

PersonaLedger has no location column, but the persona texts often mention
where someone lives ("a logistician from Converse, TX", "a die-hard Minnesota
Vikings fan", "the trails around Grand Prairie's parks"). This is a heuristic:

- "City, ST" mentions are the strongest signal (weight 3),
- well-known, unambiguous city names next (weight 2),
- bare state names last (weight 1).

The state with the highest total weight wins (ties go to the earliest
mention). Phrases where a state name is not a place ("Georgia O'Keeffe",
"George Washington", "New York Times") are removed first. Personas with no
signal get no state (roughly half of them), so state and region figures cover
only part of the users.
"""

import re

from ..us_states import STATE_CODES

_CODES = set(STATE_CODES.values())

# Phrases that contain a state name but don't say where someone lives.
_FALSE_POSITIVES = [
    "Georgia O'Keeffe", "Georgia O’Keeffe", "George Washington", "Washington Irving",
    "Denzel Washington", "Booker T. Washington", "Washington Post", "Virginia Woolf",
    "Tennessee Williams", "Indiana Jones", "Kentucky Fried", "Texas Hold", "Hannah Montana",
    "Joe Montana", "New York Times", "Kansas City", "New Mexican", "Texas-style", "Tex-Mex",
]  # fmt: skip

# Washington, D.C. would otherwise count as Washington state.
_DC = re.compile(r"Washington,? D\.?C\.?")

_CITIES = {
    "New York City": "NY", "NYC": "NY", "Manhattan": "NY", "Brooklyn": "NY", "Queens": "NY",
    "Los Angeles": "CA", "San Francisco": "CA", "San Diego": "CA", "San Jose": "CA",
    "Sacramento": "CA", "Oakland": "CA", "Chicago": "IL", "Houston": "TX", "Dallas": "TX",
    "Austin": "TX", "San Antonio": "TX", "Fort Worth": "TX", "El Paso": "TX", "Grand Prairie": "TX",
    "Phoenix": "AZ", "Tucson": "AZ", "Philadelphia": "PA", "Pittsburgh": "PA", "Miami": "FL",
    "Orlando": "FL", "Tampa": "FL", "Jacksonville": "FL", "Seattle": "WA", "Spokane": "WA",
    "Denver": "CO", "Boston": "MA", "Detroit": "MI", "Nashville": "TN", "Memphis": "TN",
    "Knoxville": "TN", "Baltimore": "MD", "Milwaukee": "WI", "Albuquerque": "NM",
    "Las Vegas": "NV", "Atlanta": "GA", "Minneapolis": "MN", "New Orleans": "LA",
    "Cleveland": "OH", "Cincinnati": "OH", "Omaha": "NE", "Raleigh": "NC", "Charlotte": "NC",
    "Louisville": "KY", "Indianapolis": "IN", "Oklahoma City": "OK", "Tulsa": "OK",
    "Salt Lake City": "UT", "Honolulu": "HI", "Anchorage": "AK", "Boise": "ID",
    "Des Moines": "IA", "Little Rock": "AR", "Providence": "RI", "Hartford": "CT",
    "St. Louis": "MO",
}  # fmt: skip


def _alternation(words) -> str:
    # Longest first, so "West Virginia" wins over "Virginia" at the same position.
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


# "Converse, TX": a capitalized place name, a comma, then a USPS code as a whole word.
_ABBR = re.compile(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)*, (" + "|".join(sorted(_CODES)) + r")\b(?![a-z])")
_CITY = re.compile(r"\b(" + _alternation(_CITIES) + r")\b")
_STATE = re.compile(r"\b(" + _alternation(STATE_CODES) + r")\b")


def infer_state(text: str) -> str | None:
    """USPS code of the state ``text`` most likely places its persona in, or None."""
    for phrase in _FALSE_POSITIVES:
        text = text.replace(phrase, " ")
    text = _DC.sub(" District of Columbia ", text)

    scores: dict[str, int] = {}
    first_seen: dict[str, int] = {}

    def add(code: str, weight: int, position: int) -> None:
        scores[code] = scores.get(code, 0) + weight
        first_seen.setdefault(code, position)

    for m in _ABBR.finditer(text):
        add(m.group(1), 3, m.start())
    for m in _CITY.finditer(text):
        add(_CITIES[m.group(1)], 2, m.start())
    for m in _STATE.finditer(text):
        add(STATE_CODES[m.group(1)], 1, m.start())

    if not scores:
        return None
    return max(scores, key=lambda code: (scores[code], -first_seen[code]))
