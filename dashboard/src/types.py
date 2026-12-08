"""Data shapes for the dashboard (port of ``dashboard/src/types.ts``).

TypedDicts describe the plain dicts loaded from ``data/mock.json``; they are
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


# One day of sales: {"date": "2025-09-01", "<sectorKey>": amount, ...}.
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
        "series": list[DailySales],
    },
)

ActivityHeatmapData = TypedDict(
    "ActivityHeatmapData",
    {
        "id": str,
        "label": str,
        "metric": str,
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
        "dimensions": list[Dimension],
        "dateRange": DateRange,
        "states": list[StateSales],
    },
)
