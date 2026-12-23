"""Single headline number with its change vs a comparison period (port of KpiCard.tsx).

Static: it renders once from data and needs no callbacks.
"""

from dash import html

from ..formatting import format_value
from ..types import KpiCardData
from .dimension_list import dimension_list
from .edit_button import edit_button
from .icons import icon


def _delta(card: KpiCardData) -> html.P | None:
    delta = card.get("delta")
    if not delta:
        return None
    direction = "down" if delta["value"] < 0 else "up"
    return html.P(
        [
            # The arrow is an "up" triangle rotated for "down" (see KpiCard.css).
            icon("arrow", f"kpi-arrow kpi-arrow--{direction}"),
            html.Span(
                f"{'−' if direction == 'down' else '+'}{format_value(delta['value'], delta['format'])}",
                className="kpi-card__delta-value",
            ),
            html.Span(delta["comparison"], className="kpi-card__delta-comparison"),
        ],
        className=f"kpi-card__delta kpi-card__delta--{direction}",
    )


def kpi_card(card: KpiCardData) -> html.Article:
    return html.Article(
        [
            html.Header(
                [html.H2(card["label"], className="kpi-card__label"), edit_button(card["label"], card["id"], "kpi")],
                className="kpi-card__header",
            ),
            html.P(format_value(card["value"], card["format"]), className="kpi-card__value"),
            _delta(card),
            html.Div(
                dimension_list(card["dimensions"], card["dateRange"]),
                className="kpi-card__dimensions",
            ),
        ],
        className="kpi-card",
        id=f"kpi-{card['id']}",
    )
