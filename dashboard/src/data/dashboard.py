"""Compute a card's data from its config (see :mod:`.config`), in the shapes of ``src/types.py``.

Definitions used throughout:

- **Spend / sales**: positive transaction amounts, excluding card payments
  ("payment thank you", the negative rows) and anything classified as a payment.
- **Periods** are resolved to exact dates by :func:`.config.resolve_period`.
  The ledger's user base ramps up through 2024 and thins out through 2027, so
  comparisons near either end pick up that churn.
- **Region / state** come from :mod:`.locations`, inferred from persona text,
  and cover about 70% of users.

Results are cached per (card, config), so reopening a saved view is instant.
"""

import json
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from ..types import (
    ActivityHeatmapData,
    CardConfig,
    DateRange,
    Dimension,
    KpiCardData,
    SalesChartData,
    StateSalesMapData,
)
from ..us_states import STATE_NAMES
from .config import (
    CARD_PRESENT_OPTIONS,
    CARDS,
    INCOME_LABELS,
    METRIC_LABELS,
    card_kind,
    comparison_label,
    comparison_period,
    default_config,
    normalize_config,
    resolve_period,
)
from .sectors import SECTOR_LABELS
from .sources import load_personas, load_transactions

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# interval -> (pandas period unit, date_range frequency of the bucket starts).
# "W" periods run Monday-Sunday, so weekly buckets start on Mondays.
_INTERVALS = {"day": ("D", "D"), "week": ("W", "W-MON"), "month": ("M", "MS")}

# --- row selection -----------------------------------------------------------


def _spend(start: date, end: date, config: CardConfig) -> pd.DataFrame:
    """Spend rows from ``start`` to ``end`` (inclusive) matching the config's filters,
    with the persona columns (income_level, state, region) attached."""
    tx = load_transactions()
    ts = tx["ts"].to_numpy()
    mask = (ts >= np.datetime64(start)) & (ts < np.datetime64(end + timedelta(days=1)))
    mask &= (tx["amount"].to_numpy() > 0) & (tx["sector"] != "payment").to_numpy()
    if config["sectors"]:
        mask &= tx["sector"].isin(config["sectors"]).to_numpy()
    if config["card_present"] != "any":
        mask &= (tx["card_present"] == (config["card_present"] == "yes")).fillna(False).to_numpy()

    rows = tx[mask]
    personas = load_personas().reindex(rows["user_id"])
    rows = rows.assign(
        income_level=personas["income_level"].to_numpy(),
        state=personas["state"].to_numpy(),
        region=personas["region"].to_numpy(),
    )
    if config["income_levels"]:
        rows = rows[rows["income_level"].isin(config["income_levels"])]
    if config["regions"]:
        rows = rows[rows["region"].isin(config["regions"])]
    return rows


def _measure(rows: pd.DataFrame, metric: str) -> float:
    if metric == "transactions":
        return float(len(rows))
    total = float(rows["amount"].sum())
    if metric == "avg_ticket":
        return round(total / len(rows), 2) if len(rows) else 0.0
    return round(total, 2)


def _metric_format(metric: str) -> str:
    return "number" if metric == "transactions" else "currency"


def _pct_change(current: float, prior: float) -> float:
    return round(float(current / prior - 1) * 100, 1) if prior else 0.0


# --- dimension pills ---------------------------------------------------------


def _list_value(values: list[str], labels: dict[str, str], limit: int = 2) -> str:
    if not values:
        return "All"
    names = [labels.get(v, v) for v in values]
    return ", ".join(names) if len(names) <= limit else f"{', '.join(names[:limit])} +{len(names) - limit}"


def _dimensions(config: CardConfig, *, sectors: bool = True) -> list[Dimension]:
    """Pills describing a config's filters. "All" filters are shown only for
    merchant type and income level, so cards stay compact."""
    dims: list[Dimension] = []
    if sectors:
        dims.append({"label": "Merchant type", "value": _list_value(config["sectors"], SECTOR_LABELS)})
    if config["income_levels"] or sectors:
        dims.append({"label": "Income level", "value": _list_value(config["income_levels"], INCOME_LABELS)})
    if config["regions"]:
        dims.append({"label": "Region", "value": f"{_list_value(config['regions'], {})} (inferred)"})
    if config["card_present"] != "any":
        labels = {o["value"]: o["label"] for o in CARD_PRESENT_OPTIONS}
        dims.append({"label": "Card", "value": labels[config["card_present"]]})
    return dims


def _exact(start: date, end: date) -> DateRange:
    return {"type": "exact", "start": start.isoformat(), "end": end.isoformat()}


# --- cards -------------------------------------------------------------------


def _kpi(card_id: str, config: CardConfig) -> KpiCardData:
    start, end = resolve_period(config["period"])
    metric = config["metric"]
    value = _measure(_spend(start, end, config), metric)
    card: KpiCardData = {
        "id": card_id,
        "label": config["label"],
        "value": value,
        "format": _metric_format(metric),  # type: ignore[typeddict-item]
        "dimensions": _dimensions(config),
        "dateRange": _exact(start, end),
    }
    prior_period = comparison_period(config["period"], config["comparison"])
    if prior_period:
        prior = _measure(_spend(*prior_period, config), metric)
        absolute = config["delta_format"] == "absolute"
        card["delta"] = {
            "value": round(value - prior, 2) if absolute else _pct_change(value, prior),
            "format": _metric_format(metric) if absolute else "percent",  # type: ignore[typeddict-item]
            "comparison": comparison_label(config["period"], config["comparison"]),
        }
    return card


def _sales(card_id: str, config: CardConfig) -> SalesChartData:
    start, end = resolve_period(config["period"])
    sectors = config["sectors"]
    rows = _spend(start, end, config)
    unit, range_freq = _INTERVALS[config["interval"]]
    # Buckets are labelled by their first day; the first one may start before
    # the period (a week or month straddling it) but only holds in-period rows.
    buckets = pd.date_range(pd.Timestamp(start).to_period(unit).start_time, end, freq=range_freq)
    totals = (
        rows.assign(bucket=rows["ts"].dt.to_period(unit).dt.start_time)
        .pivot_table(index="bucket", columns="sector", values="amount", aggfunc="sum", observed=True)
        .reindex(index=buckets, columns=sectors)
        .fillna(0.0)
        .round(2)
    )
    return {
        "id": card_id,
        "label": config["label"],
        "dimensions": _dimensions(config, sectors=False),
        "dateRange": _exact(start, end),
        "sectors": [{"key": key, "label": SECTOR_LABELS[key]} for key in sectors],
        "interval": config["interval"],
        "series": [
            {"date": day.date().isoformat(), **{key: float(row[key]) for key in sectors}}
            for day, row in totals.iterrows()
        ],
    }


def _heatmap(card_id: str, config: CardConfig) -> ActivityHeatmapData:
    start, end = resolve_period(config["period"])
    metric = "spend" if config["metric"] == "spend" else "transactions"
    rows = _spend(start, end, config)
    # Bills and subscriptions are logged at exactly 00:00:00 with no real time
    # of day; left in, they'd swamp the midnight column.
    rows = rows[rows["ts"] != rows["ts"].dt.normalize()]
    weekday, hour = rows["ts"].dt.weekday, rows["ts"].dt.hour
    if metric == "spend":
        grid = rows.groupby([weekday, hour])["amount"].sum().unstack()
    else:
        grid = pd.crosstab(weekday, hour)
    grid = grid.reindex(index=range(7), columns=range(24)).fillna(0)
    return {
        "id": card_id,
        "label": config["label"],
        "metric": METRIC_LABELS[metric],
        "format": _metric_format(metric),  # type: ignore[typeddict-item]
        "dimensions": [*_dimensions(config), {"label": "Timestamps", "value": "With time of day"}],
        "dateRange": _exact(start, end),
        "days": WEEKDAYS,
        "values": grid.round(2).to_numpy().tolist(),
    }


def _state_map(card_id: str, config: CardConfig) -> StateSalesMapData:
    start, end = resolve_period(config["period"])
    # The map is a change map, so it always compares against something.
    comparison = config["comparison"] if config["comparison"] != "none" else "previous_year"
    prior_start, prior_end = comparison_period(config["period"], comparison)  # type: ignore[misc]
    current = _spend(start, end, config).groupby("state")["amount"].sum()
    prior = _spend(prior_start, prior_end, config).groupby("state")["amount"].sum()
    both = pd.DataFrame({"sales": current, "prior": prior}).dropna()
    both = both[(both["sales"] > 0) & (both["prior"] > 0)]
    comparison_name = "Year over year" if comparison == "previous_year" else "Previous period"
    return {
        "id": card_id,
        "label": config["label"],
        "metric": "Sales",
        "comparison": comparison_name,
        "dimensions": [
            *_dimensions(config),
            {"label": "Comparison", "value": comparison_name},
            {"label": "Location", "value": "Inferred from persona"},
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


_BUILDERS = {"kpi": _kpi, "sales": _sales, "heatmap": _heatmap, "map": _state_map}


@lru_cache(maxsize=256)
def _card_data_cached(card_id: str, config_json: str) -> dict:
    return _BUILDERS[card_kind(card_id)](card_id, json.loads(config_json))


def card_data(card_id: str, config: dict | None = None) -> dict:
    """The data a card renders, for ``config`` (validated; defaults when None)."""
    clean = normalize_config(card_id, config) if config is not None else default_config(card_id)
    return _card_data_cached(card_id, json.dumps(clean, sort_keys=True))


def card_ids() -> list[str]:
    return list(CARDS)
