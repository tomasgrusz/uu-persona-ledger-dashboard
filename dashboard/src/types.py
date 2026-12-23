"""Data shapes for the dashboard (port of ``dashboard/src/types.ts``).

TypedDicts describe the plain dicts built by ``data/dashboard.py``; they are
for editors and type checkers only and are not validated at runtime.
"""

from typing import Literal, NotRequired, TypedDict, Union

ValueFormat = Literal["currency", "number", "percent"]


class RollingDateRange(TypedDict):
    type: Literal["rolling"]
    days: int


class ExactDateRange(TypedDict):
    type: Literal["exact"]
    # ISO dates, e.g. "2025-09-01"
    start: str
    end: str


DateRange = Union[RollingDateRange, ExactDateRange]


class Dimension(TypedDict):
    label: str
    value: str


class Delta(TypedDict):
    value: float
    format: ValueFormat
    comparison: str


# Keys are camelCase to match the JSON (and the React types) one-to-one.
KpiCardData = TypedDict(
    "KpiCardData",
    {
        "id": str,
        "label": str,
        "value": float,
        "format": ValueFormat,
        "dimensions": list[Dimension],
        "dateRange": DateRange,
        "delta": NotRequired[Delta],
    },
)


class Sector(TypedDict):
    key: str
    label: str


# One bucket of sales: {"date": "2025-09-01", "<sectorKey>": amount, ...};
# "date" is the first day of the day/week/month.
# Sector keys are dynamic, so this cannot be expressed as a TypedDict.
DailySales = dict[str, Union[float, str]]

SalesChartData = TypedDict(
    "SalesChartData",
    {
        "id": str,
        "label": str,
        "dimensions": list[Dimension],
        "dateRange": DateRange,
        "sectors": list[Sector],
        # Bucket size of each series row: "day", "week" or "month".
        "interval": str,
        "series": list[DailySales],
    },
)

ActivityHeatmapData = TypedDict(
    "ActivityHeatmapData",
    {
        "id": str,
        "label": str,
        "metric": str,
        # How cell values are formatted (counts vs amounts).
        "format": ValueFormat,
        "dimensions": list[Dimension],
        "dateRange": DateRange,
        "days": list[str],
        # values[day_index][hour], hour 0-23
        "values": list[list[float]],
    },
)


class StateSales(TypedDict):
    # Full state name, e.g. "New York" (mapped to a USPS code for Plotly)
    state: str
    sales: float
    # Percent change vs the comparison period
    change: float


StateSalesMapData = TypedDict(
    "StateSalesMapData",
    {
        "id": str,
        "label": str,
        "metric": str,
        # What "change" is measured against, e.g. "Year over year".
        "comparison": NotRequired[str],
        "dimensions": list[Dimension],
        "dateRange": DateRange,
        "states": list[StateSales],
    },
)


# --- editable card settings ------------------------------------------------

CardKind = Literal["kpi", "sales", "heatmap", "map"]
Metric = Literal["spend", "transactions", "avg_ticket"]
PeriodPreset = Literal[
    "last_7_days", "last_30_days", "last_90_days", "last_365_days",
    "month", "quarter", "year", "custom",
]  # fmt: skip
Comparison = Literal["previous_period", "previous_year", "none"]


class Period(TypedDict):
    preset: PeriodPreset
    # ISO date the period ends on (custom ranges use start too).
    end: str
    start: NotRequired[str]


class CardConfig(TypedDict):
    """What a card shows; edited in the card's editor (see components/card_editor.py).

    Empty filter lists mean "all". Keys a card kind doesn't use are ignored.
    """

    version: int
    label: str
    metric: Metric
    sectors: list[str]
    income_levels: list[str]
    regions: list[str]
    # "any", "yes" or "no"
    card_present: str
    period: Period
    comparison: Comparison
    # KPI delta: "percent" or "absolute"
    delta_format: str
    # Sales chart bucket: "day", "week" or "month"
    interval: str
