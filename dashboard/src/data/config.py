"""Editable card settings: defaults, choices, validation and period arithmetic.

Every card on the page is described by a :class:`~src.types.CardConfig`. The
defaults below reproduce the original dashboard. The card editor
(``components/card_editor.py``) lets users change a copy, which is kept in
the browser's localStorage, and :mod:`.dashboard` turns a config into the
card's data.
"""

import os
from copy import deepcopy
from datetime import date, timedelta

import pandas as pd

from ..types import CardConfig, CardKind, Period
from .sectors import SECTOR_LABELS

# Bump when CardConfig changes shape: configs saved by older versions are
# then dropped in favour of the defaults.
CONFIG_VERSION = 1

# Default end of every period. The ledger is synthetic and runs from 2024-01
# to 2027-12, with users joining through 2024 and dropping out through 2027;
# this date sits in the busiest stretch. Override with LEDGER_AS_OF.
AS_OF = date.fromisoformat(os.environ.get("LEDGER_AS_OF", "2025-12-31"))

# Dates the ledger covers; bounds for the date pickers.
DATA_START = date(2024, 1, 1)
DATA_END = date(2027, 12, 31)

# --- choices -----------------------------------------------------------------

SECTOR_OPTIONS = [
    {"label": label, "value": key} for key, label in SECTOR_LABELS.items() if key != "payment"
]
INCOME_LABELS = {
    "no income": "No income",
    "low income": "Low income",
    "med income": "Medium income",
    "high income": "High income",
    "very high income": "Very high income",
}
INCOME_OPTIONS = [{"label": label, "value": key} for key, label in INCOME_LABELS.items()]
REGION_OPTIONS = [{"label": r, "value": r} for r in ("Northeast", "Midwest", "South", "West")]
CARD_PRESENT_OPTIONS = [
    {"label": "Any", "value": "any"},
    {"label": "In person", "value": "yes"},
    {"label": "Not present", "value": "no"},
]
METRIC_LABELS = {"spend": "Spend", "transactions": "Transactions", "avg_ticket": "Average transaction"}
PERIOD_OPTIONS = [
    {"label": "Last 7 days", "value": "last_7_days"},
    {"label": "Last 30 days", "value": "last_30_days"},
    {"label": "Last 90 days", "value": "last_90_days"},
    {"label": "Last 365 days", "value": "last_365_days"},
    {"label": "Last full month", "value": "month"},
    {"label": "Last full quarter", "value": "quarter"},
    {"label": "Last full year", "value": "year"},
    {"label": "Custom range", "value": "custom"},
]
COMPARISON_OPTIONS = [
    {"label": "Previous period", "value": "previous_period"},
    {"label": "Same period last year", "value": "previous_year"},
    {"label": "None", "value": "none"},
]
INTERVAL_OPTIONS = [
    {"label": "Daily", "value": "day"},
    {"label": "Weekly", "value": "week"},
    {"label": "Monthly", "value": "month"},
]

# The sales chart has eight series colors (theme.py), so at most eight sectors.
MAX_CHART_SECTORS = 8

_ROLLING_DAYS = {"last_7_days": 7, "last_30_days": 30, "last_90_days": 90, "last_365_days": 365}

# --- defaults ----------------------------------------------------------------

_BASE: CardConfig = {
    "version": CONFIG_VERSION,
    "label": "",
    "metric": "spend",
    "sectors": [],
    "income_levels": [],
    "regions": [],
    "card_present": "any",
    "period": {"preset": "last_30_days", "end": AS_OF.isoformat()},
    "comparison": "previous_period",
    "delta_format": "percent",
    "interval": "day",
}


def _config(**overrides) -> CardConfig:
    return {**deepcopy(_BASE), **overrides}  # type: ignore[return-value]


def _period(preset: str) -> Period:
    return {"preset": preset, "end": AS_OF.isoformat()}  # type: ignore[typeddict-item]


# Card id -> (kind, default config), in page order.
CARDS: dict[str, tuple[CardKind, CardConfig]] = {
    "total-spend": ("kpi", _config(label="Total spend", period=_period("last_30_days"))),
    "restaurant-spend-high-income": (
        "kpi",
        _config(
            label="Restaurant spend",
            sectors=["restaurant"],
            income_levels=["high income"],
            period=_period("quarter"),
            delta_format="absolute",
        ),
    ),
    "daily-sales-by-sector": (
        "sales",
        _config(
            label="Sales by sector",
            sectors=["grocery_store", "restaurant", "gas_station", "coffee_shop"],
            regions=["Midwest"],
            card_present="yes",
            period=_period("month"),
        ),
    ),
    "transactions-by-hour": (
        "heatmap",
        _config(
            label="Transactions by day and hour",
            metric="transactions",
            regions=["Midwest"],
            period=_period("last_90_days"),
        ),
    ),
    "state-sales-yoy": (
        "map",
        _config(label="Sales change by state", period=_period("last_90_days"), comparison="previous_year"),
    ),
}


def default_config(card_id: str) -> CardConfig:
    return deepcopy(CARDS[card_id][1])


def card_kind(card_id: str) -> CardKind:
    return CARDS[card_id][0]


# --- validation --------------------------------------------------------------


def _iso(value, fallback: date) -> str:
    try:
        d = date.fromisoformat(str(value)[:10])
    except ValueError:
        return fallback.isoformat()
    return min(max(d, DATA_START), DATA_END).isoformat()


def _subset(values, options: list[dict]) -> list[str]:
    allowed = [o["value"] for o in options]
    chosen = set(values or [])
    return [v for v in allowed if v in chosen]  # keep the options' order


def _choice(value, options: list[dict], fallback: str) -> str:
    return value if value in {o["value"] for o in options} else fallback


def normalize_config(card_id: str, config: dict | None) -> CardConfig:
    """A complete, valid config: unknown or stale input falls back to the card's defaults.

    Used on everything read back from the browser, so the data layer can trust it.
    """
    default = default_config(card_id)
    if not isinstance(config, dict) or config.get("version") != CONFIG_VERSION:
        return default

    period = config.get("period") if isinstance(config.get("period"), dict) else {}
    preset = _choice(period.get("preset"), PERIOD_OPTIONS, default["period"]["preset"])
    end = _iso(period.get("end"), AS_OF)
    clean_period: Period = {"preset": preset, "end": end}  # type: ignore[typeddict-item]
    if preset == "custom":
        start = _iso(period.get("start"), date.fromisoformat(end) - timedelta(days=29))
        clean_period["start"], clean_period["end"] = min(start, end), max(start, end)

    label = str(config.get("label") or "").strip()[:80] or default["label"]
    sectors = _subset(config.get("sectors"), SECTOR_OPTIONS)
    if card_kind(card_id) == "sales":
        sectors = sectors[:MAX_CHART_SECTORS] or default["sectors"]
    metric_options = [{"value": m} for m in METRIC_LABELS]

    return {
        "version": CONFIG_VERSION,
        "label": label,
        "metric": _choice(config.get("metric"), metric_options, default["metric"]),  # type: ignore[typeddict-item]
        "sectors": sectors,
        "income_levels": _subset(config.get("income_levels"), INCOME_OPTIONS),
        "regions": _subset(config.get("regions"), REGION_OPTIONS),
        "card_present": _choice(config.get("card_present"), CARD_PRESENT_OPTIONS, "any"),
        "period": clean_period,
        "comparison": _choice(config.get("comparison"), COMPARISON_OPTIONS, default["comparison"]),  # type: ignore[typeddict-item]
        "delta_format": _choice(
            config.get("delta_format"), [{"value": "percent"}, {"value": "absolute"}], "percent"
        ),
        "interval": _choice(config.get("interval"), INTERVAL_OPTIONS, "day"),
    }


# --- periods -----------------------------------------------------------------


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _quarter_start(d: date) -> date:
    return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def _full(end: date, start_of) -> tuple[date, date]:
    """The calendar unit (month/quarter/year) ending on ``end``, or the last complete one before it."""
    if start_of(end + timedelta(days=1)) != end + timedelta(days=1):
        end = start_of(end) - timedelta(days=1)
    return start_of(end), end


_UNIT_STARTS = {
    "month": _month_start,
    "quarter": _quarter_start,
    "year": lambda d: date(d.year, 1, 1),
}


def resolve_period(period: Period) -> tuple[date, date]:
    """Inclusive (start, end) dates of a period."""
    end = date.fromisoformat(period["end"])
    preset = period["preset"]
    if preset in _ROLLING_DAYS:
        return end - timedelta(days=_ROLLING_DAYS[preset] - 1), end
    if preset in _UNIT_STARTS:
        return _full(end, _UNIT_STARTS[preset])
    return date.fromisoformat(period["start"]), end


def year_earlier(d: date) -> date:
    return (pd.Timestamp(d) - pd.DateOffset(years=1)).date()


def comparison_period(period: Period, comparison: str) -> tuple[date, date] | None:
    """The period a card compares against, or None."""
    start, end = resolve_period(period)
    if comparison == "previous_year":
        return year_earlier(start), year_earlier(end)
    if comparison == "previous_period":
        if period["preset"] in _UNIT_STARTS:
            return _full(start - timedelta(days=1), _UNIT_STARTS[period["preset"]])
        length = (end - start).days + 1
        return start - timedelta(days=length), start - timedelta(days=1)
    return None


def comparison_label(period: Period, comparison: str) -> str:
    if comparison == "previous_year":
        return "vs same period last year"
    preset = period["preset"]
    if preset in _UNIT_STARTS:
        return f"vs previous {preset}"
    start, end = resolve_period(period)
    return f"vs prior {(end - start).days + 1} days"
