"""Pill list of the filters behind a card, plus its period (port of DimensionList.tsx)."""

from dash import html

from ..formatting import format_date_range
from ..types import DateRange, Dimension


def _item(label: str, value: str) -> html.Div:
    return html.Div([html.Dt(label), html.Dd(value)], className="dimension-list__item")


def dimension_list(dimensions: list[Dimension], date_range: DateRange) -> html.Dl:
    return html.Dl(
        [_item(d["label"], d["value"]) for d in dimensions]
        + [_item("Period", format_date_range(date_range))],
        className="dimension-list",
    )
