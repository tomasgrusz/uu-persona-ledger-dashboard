"""Compute every card's data from the ledger, in the shapes of ``src/types.py``.

Definitions used throughout:

- **Spend / sales**: positive transaction amounts, excluding card payments
  ("payment thank you", the negative rows) and anything classified as a payment.
- **Periods** end on ``AS_OF`` and are shown as exact dates. The ledger is
  synthetic and runs from 2024-01 to 2027-12, with users joining through 2024
  and dropping out through 2027, so totals ramp up and tail off at the edges.
  The default ``AS_OF`` (2025-12-31) sits in the busiest stretch, but
  comparisons still pick up part of that churn (year over year leans
  negative). Override it with the
  ``LEDGER_AS_OF`` environment variable (ISO date).
- **Region / state** come from :mod:`.locations`, inferred from persona text,
  and cover about 70% of users.
"""

import os
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from ..types import (
    ActivityHeatmapData,
    DateRange,
    KpiCardData,
    SalesChartData,
    StateSalesMapData,
)
from ..us_states import STATE_NAMES
from .sectors import SECTOR_LABELS
from .sources import load_personas, load_transactions

AS_OF = date.fromisoformat(os.environ.get("LEDGER_AS_OF", "2025-12-31"))

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CHART_SECTORS = ["grocery_store", "restaurant", "gas_station", "coffee_shop"]
_HIGH_INCOME = "high income"
_INCOME_LABELS = {_HIGH_INCOME: "High income"}

_LOCATION_DIMENSION = {"label": "Location", "value": "Inferred from persona"}


# --- periods ---------------------------------------------------------------


def _exact(start: date, end: date) -> DateRange:
    return {"type": "exact", "start": start.isoformat(), "end": end.isoformat()}


def _last_days(days: int, end: date = AS_OF) -> tuple[date, date]:
    return end - timedelta(days=days - 1), end


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _last_full_month(end: date = AS_OF) -> tuple[date, date]:
    """The calendar month ending on ``end``, or the one before it if ``end`` is mid-month."""
    if (end + timedelta(days=1)).day != 1:
        end = _month_start(end) - timedelta(days=1)
    return _month_start(end), end


def _quarter_start(d: date) -> date:
    return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def _last_full_quarter(end: date = AS_OF) -> tuple[date, date]:
    """The calendar quarter ending on ``end``, or the previous one if ``end`` is mid-quarter."""
    next_day = end + timedelta(days=1)
    if not (next_day.day == 1 and next_day.month in (1, 4, 7, 10)):
        end = _quarter_start(end) - timedelta(days=1)
    return _quarter_start(end), end


def _year_earlier(d: date) -> date:
    return (pd.Timestamp(d) - pd.DateOffset(years=1)).date()


# --- row selection ---------------------------------------------------------


def _spend(
    start: date,
    end: date,
    *,
    sectors: list[str] | None = None,
    card_present: bool | None = None,
    income_level: str | None = None,
    region: str | None = None,
) -> pd.DataFrame:
    """Spend rows from ``start`` to ``end`` (inclusive), with persona columns attached."""
    tx = load_transactions()
    ts = tx["ts"].to_numpy()
    mask = (ts >= np.datetime64(start)) & (ts < np.datetime64(end + timedelta(days=1)))
    mask &= (tx["amount"].to_numpy() > 0) & (tx["sector"] != "payment").to_numpy()
    if sectors is not None:
        mask &= tx["sector"].isin(sectors).to_numpy()
    if card_present is not None:
        mask &= (tx["card_present"] == card_present).fillna(False).to_numpy()

    rows = tx[mask]
    personas = load_personas().reindex(rows["user_id"])
    rows = rows.assign(
        income_level=personas["income_level"].to_numpy(),
        state=personas["state"].to_numpy(),
        region=personas["region"].to_numpy(),
    )
    if income_level is not None:
        rows = rows[rows["income_level"] == income_level]
    if region is not None:
        rows = rows[rows["region"] == region]
    return rows


def _total(rows: pd.DataFrame) -> float:
    return round(float(rows["amount"].sum()), 2)


def _pct_change(current: float, prior: float) -> float:
    return round(float(current / prior - 1) * 100, 1) if prior else 0.0


# --- cards -----------------------------------------------------------------


def _total_spend_card() -> KpiCardData:
    start, end = _last_days(30)
    prior_start, prior_end = _last_days(30, start - timedelta(days=1))
    current, prior = _total(_spend(start, end)), _total(_spend(prior_start, prior_end))
    return {
        "id": "total-spend",
        "label": "Total spend",
        "value": current,
        "format": "currency",
        "dimensions": [
            {"label": "Merchant type", "value": "All"},
            {"label": "Income level", "value": "All"},
        ],
        "dateRange": _exact(start, end),
        "delta": {"value": _pct_change(current, prior), "format": "percent", "comparison": "vs prior 30 days"},
    }


def _restaurant_high_income_card() -> KpiCardData:
    start, end = _last_full_quarter()
    prior_start, prior_end = _last_full_quarter(start - timedelta(days=1))
    filters = dict(sectors=["restaurant"], income_level=_HIGH_INCOME)
    current = _total(_spend(start, end, **filters))
    prior = _total(_spend(prior_start, prior_end, **filters))
    return {
        "id": "restaurant-spend-high-income",
        "label": "Restaurant spend",
        "value": current,
        "format": "currency",
        "dimensions": [
            {"label": "Merchant type", "value": SECTOR_LABELS["restaurant"]},
            {"label": "Income level", "value": _INCOME_LABELS[_HIGH_INCOME]},
        ],
        "dateRange": _exact(start, end),
        "delta": {"value": round(current - prior, 2), "format": "currency", "comparison": "vs previous quarter"},
    }


def _sales_chart() -> SalesChartData:
    start, end = _last_full_month()
    rows = _spend(start, end, sectors=CHART_SECTORS, card_present=True, region="Midwest")
    daily = (
        rows.assign(date=rows["ts"].dt.normalize())
        .pivot_table(index="date", columns="sector", values="amount", aggfunc="sum", observed=True)
        .reindex(index=pd.date_range(start, end), columns=CHART_SECTORS)
        .fillna(0.0)
        .round(2)
    )
    return {
        "id": "daily-sales-by-sector",
        "label": "Daily sales by sector",
        "dimensions": [
            {"label": "Region", "value": "Midwest (inferred)"},
            {"label": "Card present", "value": "Yes"},
        ],
        "dateRange": _exact(start, end),
        "sectors": [{"key": key, "label": SECTOR_LABELS[key]} for key in CHART_SECTORS],
        "series": [
            {"date": day.date().isoformat(), **{key: float(row[key]) for key in CHART_SECTORS}}
            for day, row in daily.iterrows()
        ],
    }


def _activity_heatmap() -> ActivityHeatmapData:
    start, end = _last_days(90)
    rows = _spend(start, end, region="Midwest")
    # Bills and subscriptions are logged at exactly 00:00:00 with no real time
    # of day; left in, they'd swamp the midnight column.
    rows = rows[rows["ts"] != rows["ts"].dt.normalize()]
    counts = (
        pd.crosstab(rows["ts"].dt.weekday, rows["ts"].dt.hour)
        .reindex(index=range(7), columns=range(24))
        .fillna(0)
        .astype(int)
    )
    return {
        "id": "transactions-by-hour",
        "label": "Transactions by day and hour",
        "metric": "Transactions",
        "dimensions": [
            {"label": "Region", "value": "Midwest (inferred)"},
            {"label": "Merchant type", "value": "All"},
            {"label": "Timestamps", "value": "With time of day"},
        ],
        "dateRange": _exact(start, end),
        "days": WEEKDAYS,
        "values": counts.to_numpy().tolist(),
    }


def _state_sales_map() -> StateSalesMapData:
    start, end = _last_days(90)
    current = _spend(start, end).groupby("state")["amount"].sum()
    prior = _spend(_year_earlier(start), _year_earlier(end)).groupby("state")["amount"].sum()
    both = pd.DataFrame({"sales": current, "prior": prior}).dropna()
    both = both[(both["sales"] > 0) & (both["prior"] > 0)]
    return {
        "id": "state-sales-yoy",
        "label": "Sales change by state",
        "metric": "Sales",
        "dimensions": [
            {"label": "Merchant type", "value": "All"},
            {"label": "Comparison", "value": "Year over year"},
            _LOCATION_DIMENSION,
        ],
        "dateRange": _exact(start, end),
        "states": [
            {
                "state": STATE_NAMES[code],
                "sales": round(float(row["sales"]), 2),
                "change": _pct_change(row["sales"], row["prior"]),
            }
            for code, row in both.sort_index().iterrows()
        ],
    }


@lru_cache(maxsize=1)
def load_dashboard() -> dict:
    """All card data, computed once per process (the ledger is static)."""
    return {
        "kpiCards": [_total_spend_card(), _restaurant_high_income_card()],
        "salesChart": _sales_chart(),
        "activityHeatmap": _activity_heatmap(),
        "stateSalesMap": _state_sales_map(),
    }
