"""Transactions (or spend) by weekday x hour (port of ActivityHeatmap.tsx).

React drew this as a CSS grid of <span>s. Here it is a Plotly ``Heatmap`` with
2px cell gaps and a stepped colorscale, so cells fall into the same 7 equal-width
bins of the sequential ramp as before.
"""

import plotly.graph_objects as go
from dash import MATCH, Input, Output, callback, dcc, html

from ..formatting import format_hour, format_hour_short, format_number, format_value
from ..theme import (
    DEFAULT_THEME,
    GRAPH_CONFIG,
    THEME_STORE_ID,
    ChartTheme,
    base_layout,
    chart_theme,
    discrete_colorscale,
)
from ..types import ActivityHeatmapData
from .dimension_list import dimension_list
from .edit_button import edit_button

HOURS = list(range(24))
HOUR_TICKS = [0, 3, 6, 9, 12, 15, 18, 21]

_GRAPH = "activity-heatmap-graph"
_DATA = "activity-heatmap-data"


def _extent(values: list[list[float]]) -> tuple[float, float]:
    flat = [v for row in values for v in row]
    return min(flat), max(flat)


def _cell_text(value: float, heatmap: ActivityHeatmapData) -> str:
    """Hover value: full count ("10,378") or compact amount ("$12.3K")."""
    if heatmap.get("format", "number") == "number":
        return format_number(value)
    return format_value(value, heatmap["format"])


def build_heatmap_figure(heatmap: ActivityHeatmapData, theme: ChartTheme) -> go.Figure:
    days, values = heatmap["days"], heatmap["values"]
    low, high = _extent(values)

    # Hover text per cell: ("Mon · 6 PM–7 PM", "10,378").
    customdata = [
        [
            [f"{day} · {format_hour(h)}–{format_hour((h + 1) % 24)}", _cell_text(values[d][h], heatmap)]
            for h in HOURS
        ]
        for d, day in enumerate(days)
    ]

    fig = go.Figure(
        go.Heatmap(
            z=values,
            x=HOURS,
            y=days,
            zmin=low,
            # Guard against a flat dataset, which would make a zero-width scale.
            zmax=high if high > low else low + 1,
            colorscale=discrete_colorscale(theme.sequential),
            showscale=False,  # the HTML legend above the plot replaces the colorbar
            xgap=2,
            ygap=2,
            customdata=customdata,
            hovertemplate=(
                "%{customdata[0]}<br>"
                f"{heatmap['metric']}: <b>%{{customdata[1]}}</b><extra></extra>"
            ),
        )
    )
    # Shared theme layout first; the chart-specific settings below override it.
    fig.update_layout(base_layout(theme))
    fig.update_layout(
        xaxis=dict(
            tickvals=HOUR_TICKS,
            ticktext=[format_hour_short(h) for h in HOUR_TICKS],
            showgrid=False,
            zeroline=False,
            ticks="",
            fixedrange=True,
            tickfont=dict(size=11),
        ),
        # Monday on top, as in the React grid.
        yaxis=dict(autorange="reversed", showgrid=False, zeroline=False, ticks="", fixedrange=True),
    )
    return fig


def activity_heatmap(heatmap: ActivityHeatmapData) -> html.Article:
    days, values = heatmap["days"], heatmap["values"]
    low, high = _extent(values)
    peak_index = [v for row in values for v in row].index(high)
    peak_day, peak_hour = days[peak_index // 24], peak_index % 24
    n_bins = len(chart_theme(DEFAULT_THEME).sequential)
    fmt = heatmap.get("format", "number")

    return html.Article(
        [
            dcc.Store(id={"type": _DATA, "index": heatmap["id"]}, data=heatmap),
            html.Header(
                [
                    html.Div(
                        [
                            html.H2(heatmap["label"], className="heatmap__title"),
                            html.P(
                                f"Peak {peak_day} {format_hour(peak_hour)} · "
                                f"{format_value(high, fmt)} {heatmap['metric'].lower()}",
                                className="heatmap__subtitle",
                            ),
                        ]
                    ),
                    edit_button(heatmap["label"], heatmap["id"], "heatmap"),
                ],
                className="heatmap__header",
            ),
            html.Div(
                [
                    html.Span(format_value(low, fmt)),
                    # Ramp colors come from CSS variables (nth-child), so they follow the theme.
                    html.Span(
                        [html.Span() for _ in range(n_bins)],
                        className="heatmap-legend__ramp",
                    ),
                    html.Span(format_value(high, fmt)),
                ],
                className="heatmap-legend",
                **{"aria-label": f"Color scale from {low:g} to {high:g}"},
            ),
            html.Div(
                dcc.Graph(
                    id={"type": _GRAPH, "index": heatmap["id"]},
                    figure=build_heatmap_figure(heatmap, chart_theme(DEFAULT_THEME)),
                    config=GRAPH_CONFIG,
                    className="chart-graph",
                ),
                className="heatmap__plot",
            ),
            dimension_list(heatmap["dimensions"], heatmap["dateRange"]),
        ],
        className="heatmap",
    )


@callback(
    Output({"type": _GRAPH, "index": MATCH}, "figure"),
    Input(THEME_STORE_ID, "data"),
    # Input, not State: Dash needs a MATCH wildcard among the inputs (see state_sales_map.py).
    Input({"type": _DATA, "index": MATCH}, "data"),
)
def _render(theme_mode, heatmap):
    return build_heatmap_figure(heatmap, chart_theme(theme_mode))
