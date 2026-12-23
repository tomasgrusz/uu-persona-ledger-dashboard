"""US choropleth of sales change, year over year or vs the previous period (port of StateSalesMap.tsx).

React projected the ``us-atlas`` TopoJSON (Albers USA) with d3-geo. Plotly ships
US state outlines and the Albers USA projection itself (``locationmode="USA-states"``,
``scope="usa"``), so no geo files or projection code are needed. It addresses
states by USPS code, which is why the data's state names are mapped below.
"""

import plotly.graph_objects as go
from dash import MATCH, Input, Output, callback, dcc, html

from ..formatting import format_change, format_value
from ..theme import (
    DEFAULT_THEME,
    GRAPH_CONFIG,
    THEME_STORE_ID,
    ChartTheme,
    base_layout,
    change_bin_index,
    chart_theme,
    discrete_colorscale,
)
from ..types import StateSalesMapData
from ..us_states import STATE_CODES
from .dimension_list import dimension_list
from .edit_button import edit_button

_GRAPH = "state-sales-map-graph"
_DATA = "state-sales-map-data"



def _change_label(map_data: StateSalesMapData) -> str:
    """Hover label: "YoY change" or "Change vs previous period"."""
    comparison = map_data.get("comparison", "Year over year")
    return "YoY change" if comparison == "Year over year" else f"Change vs {comparison.lower()}"


def _short_change_label(map_data: StateSalesMapData) -> str:
    comparison = map_data.get("comparison", "Year over year")
    return "YoY" if comparison == "Year over year" else "vs prior"


def build_map_figure(map_data: StateSalesMapData, theme: ChartTheme) -> go.Figure:
    states = [s for s in map_data["states"] if s["state"] in STATE_CODES]
    bins = theme.change_bins

    fig = go.Figure(
        go.Choropleth(
            locationmode="USA-states",
            locations=[STATE_CODES[s["state"]] for s in states],
            # Color by bin index (0..6) rather than raw change, so the stepped
            # colorscale reproduces the uneven bin edges (-10, -5, -1, 1, 5, 10).
            z=[change_bin_index(s["change"], bins) for s in states],
            zmin=-0.5,
            zmax=len(bins) - 0.5,
            colorscale=discrete_colorscale(tuple(b.color for b in bins)),
            showscale=False,  # HTML legend instead
            marker=dict(line=dict(color=theme.surface, width=1)),
            customdata=[
                [s["state"], format_value(s["sales"], "currency"), format_change(s["change"])]
                for s in states
            ],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                f"{map_data['metric']}: %{{customdata[1]}}<br>"
                f"{_change_label(map_data)}: %{{customdata[2]}}<extra></extra>"
            ),
        )
    )
    # Shared theme layout first; the chart-specific settings below override it.
    fig.update_layout(base_layout(theme))
    fig.update_layout(
        geo=dict(
            scope="usa",
            projection_type="albers usa",
            bgcolor="rgba(0,0,0,0)",
            # States missing from the data show in the neutral grid color.
            showland=True,
            landcolor=theme.grid,
            showlakes=False,
            subunitcolor=theme.surface,
            showframe=False,
        ),
        dragmode=False,  # static map: no pan/zoom, like the React SVG
    )
    return fig


def _subtitle(map_data: StateSalesMapData) -> str:
    states = map_data["states"]
    total = sum(s["sales"] for s in states)
    # Back out each state's prior-period sales from its change, then compare totals.
    prior_total = sum(s["sales"] / (1 + s["change"] / 100) for s in states)
    total_change = (total / prior_total - 1) * 100
    up = sum(1 for s in states if s["change"] > 0)
    down = sum(1 for s in states if s["change"] < 0)
    return (
        f"US {format_value(total, 'currency')} · {format_change(total_change)} {_short_change_label(map_data)} · "
        f"{up} states up, {down} down"
    )


def _tick_label(bound: float) -> str:
    """Legend boundary label with a true minus sign: -10 -> "−10%", 5 -> "+5%"."""
    return f"+{bound:g}%" if bound > 0 else f"{bound:g}%".replace("-", "−")


def state_sales_map(map_data: StateSalesMapData) -> html.Article:
    bins = chart_theme(DEFAULT_THEME).change_bins  # bin bounds are the same in both themes

    return html.Article(
        [
            dcc.Store(id={"type": _DATA, "index": map_data["id"]}, data=map_data),
            html.Header(
                [
                    html.Div(
                        [
                            html.H2(map_data["label"], className="state-map__title"),
                            html.P(_subtitle(map_data), className="state-map__subtitle"),
                        ]
                    ),
                    edit_button(map_data["label"], map_data["id"], "map"),
                ],
                className="state-map__header",
            ),
            # Seven swatches with the six bin boundaries labelled between them.
            html.Div(
                [
                    html.Div(
                        [html.Span() for _ in bins],
                        className="change-legend__swatches",
                    ),
                    html.Div(
                        [html.Span(_tick_label(b.min)) for b in bins[1:]],
                        className="change-legend__ticks",
                    ),
                ],
                className="change-legend",
                **{"aria-label": "Color scale for percent change"},
            ),
            html.Div(
                dcc.Graph(
                    id={"type": _GRAPH, "index": map_data["id"]},
                    figure=build_map_figure(map_data, chart_theme(DEFAULT_THEME)),
                    config=GRAPH_CONFIG,
                    className="chart-graph",
                ),
                className="state-map__plot",
            ),
            dimension_list(map_data["dimensions"], map_data["dateRange"]),
        ],
        className="state-map",
    )


@callback(
    Output({"type": _GRAPH, "index": MATCH}, "figure"),
    Input(THEME_STORE_ID, "data"),
    # An Input rather than State: Dash needs a MATCH wildcard among the inputs to
    # resolve which instance's graph to update. The data never changes, so it
    # only triggers the initial render.
    Input({"type": _DATA, "index": MATCH}, "data"),
)
def _render(theme_mode, map_data):
    return build_map_figure(map_data, chart_theme(theme_mode))
