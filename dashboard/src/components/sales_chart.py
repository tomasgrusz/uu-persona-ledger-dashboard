"""Sales per sector by day, week or month, as lines or stacked bars (port of SalesChart.tsx).

Structure:
- ``build_sales_figure`` is a pure function (data + theme + mode -> Plotly figure),
  so it can be unit tested and reused without Dash.
- ``sales_chart`` returns the card layout. The chart data is kept in a per-instance
  ``dcc.Store`` (the "props"), and the line/bar mode in another (the ``useState``).
- Two callbacks: toggle buttons -> mode, and (data, mode, theme) -> figure.
"""

import math

import plotly.graph_objects as go
from dash import ALL, MATCH, Input, Output, State, callback, ctx, dcc, html

from ..formatting import format_value
from ..theme import DEFAULT_THEME, GRAPH_CONFIG, THEME_STORE_ID, ChartTheme, base_layout, chart_theme
from ..types import DailySales, SalesChartData, Sector
from .dimension_list import dimension_list
from .edit_button import edit_button
from .icons import icon

LINE, BAR = "line", "bar"

_INTERVAL_NAMES = {"day": "daily", "week": "weekly", "month": "monthly"}
# Axis tick and hover date formats per bucket size.
_DATE_FORMATS = {
    "day": ("%b %-d", "%a, %b %-d, %Y"),
    "week": ("%b %-d", "Week of %b %-d, %Y"),
    "month": ("%b %Y", "%B %Y"),
}
_MODES = [(LINE, "Line chart", "line-chart"), (BAR, "Stacked bar chart", "bar-chart")]

# Pattern-matching ID types; "index" is the chart's id from the data.
_GRAPH = "sales-chart-graph"
_DATA = "sales-chart-data"
_MODE = SALES_MODE_STORE = "sales-chart-mode"
_MODE_BUTTON = "sales-chart-mode-button"


def _day_total(row: DailySales, sectors: list[Sector]) -> float:
    return sum(float(row[s["key"]]) for s in sectors)


def _nice_ticks(max_value: float, target_count: int = 5) -> list[float]:
    """Round axis ticks from 0 to just above max_value (0, 20K, 40K, ...).

    Plotly's own tick labels use d3 SI suffixes ("40k", "1G"). Choosing the ticks
    here lets them be labelled with ``format_value``, so the axis matches the
    rest of the dashboard ("$40K").
    """
    if max_value <= 0:
        return [0.0]
    raw_step = max_value / target_count
    magnitude = 10 ** math.floor(math.log10(raw_step))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw_step)
    return [i * step for i in range(math.ceil(max_value / step) + 1)]


def build_sales_figure(chart: SalesChartData, theme: ChartTheme, mode: str) -> go.Figure:
    sectors, series = chart["sectors"], chart["series"]
    dates = [row["date"] for row in series]
    totals = [_day_total(row, sectors) for row in series]
    tick_format, hover_format = _DATE_FORMATS[chart.get("interval", "day")]
    fig = go.Figure()

    for i, sector in enumerate(sectors):
        values = [float(row[sector["key"]]) for row in series]
        color = theme.series[i]
        # Preformatted hover text, since Plotly's d3 formats can't do "$45.9K" exactly.
        common = dict(
            x=dates,
            y=values,
            name=sector["label"],
            customdata=[format_value(v, "currency") for v in values],
            hovertemplate=f"{sector['label']}: %{{customdata}}<extra></extra>",
        )
        if mode == LINE:
            fig.add_trace(go.Scatter(**common, mode="lines", line=dict(color=color, width=2)))
            # Direct label at the end of each line, in text ink rather than series color.
            fig.add_annotation(
                x=dates[-1],
                y=values[-1],
                text=sector["label"],
                showarrow=False,
                xanchor="left",
                xshift=8,
                font=dict(color=theme.text_secondary, size=12),
            )
        else:
            fig.add_trace(
                go.Bar(
                    **common,
                    # Surface-colored outline leaves a gap between stacked segments and bars.
                    marker=dict(color=color, line=dict(color=theme.surface, width=2)),
                )
            )

    # Recharts showed a "Total" row in the tooltip. In unified hover every trace
    # contributes a row, so add an invisible trace at y=0 (inside the axis range,
    # so it doesn't stretch it) that carries the total.
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=[0] * len(dates),
            mode="lines",
            line=dict(width=0, color="rgba(0,0,0,0)"),
            customdata=[format_value(t, "currency") for t in totals],
            hovertemplate="<b>Total: %{customdata}</b><extra></extra>",
        )
    )

    # Bars stack to the daily total; lines only reach the largest single sector.
    y_max = max(totals) if mode == BAR else max(
        float(row[s["key"]]) for row in series for s in sectors
    )
    ticks = _nice_ticks(y_max)

    # Shared theme layout first; the chart-specific settings below override it.
    fig.update_layout(base_layout(theme))
    fig.update_layout(
        barmode="stack",
        bargap=0.15,
        # Rounded tops; on stacked bars Plotly rounds only the top of each stack.
        barcornerradius=4,
        # One tooltip per day listing every sector, like the Recharts tooltip.
        hovermode="x unified",
        # Right margin leaves room for the line end labels.
        margin=dict(l=0, r=96 if mode == LINE else 8, t=8, b=0),
        xaxis=dict(
            type="date",
            tickformat=tick_format,
            hoverformat=hover_format,
            showgrid=False,
            showline=True,
            linecolor=theme.grid,
            ticks="",
            fixedrange=True,
            # Vertical hover cursor in line mode (Recharts' cursor stroke).
            showspikes=mode == LINE,
            spikemode="across",
            spikesnap="cursor",
            spikethickness=1,
            spikedash="solid",
            spikecolor=theme.text_muted,
        ),
        yaxis=dict(
            range=[0, ticks[-1]],
            tickvals=ticks,
            ticktext=[format_value(t, "currency") for t in ticks],
            gridcolor=theme.grid,
            zeroline=False,
            showline=False,
            fixedrange=True,
            automargin=True,
        ),
    )
    return fig


def _mode_button(chart_id: str, mode: str, label: str, icon_name: str, active: bool) -> html.Button:
    return html.Button(
        icon(icon_name),
        id={"type": _MODE_BUTTON, "index": chart_id, "mode": mode},
        type="button",
        className="chart-toggle__button",
        title=label,
        **{"aria-label": label, "aria-pressed": "true" if active else "false"},
    )


def sales_chart(chart: SalesChartData, initial_mode: str = LINE) -> html.Article:
    chart_id = chart["id"]
    sectors = chart["sectors"]
    period_total = sum(_day_total(row, sectors) for row in chart["series"])

    return html.Article(
        [
            dcc.Store(id={"type": _DATA, "index": chart_id}, data=chart),
            dcc.Store(id={"type": _MODE, "index": chart_id}, data=initial_mode),
            html.Header(
                [
                    html.Div(
                        [
                            html.H2(chart["label"], className="sales-chart__title"),
                            html.P(
                                f"{format_value(period_total, 'currency')} total · "
                                f"{_INTERVAL_NAMES.get(chart.get('interval', 'day'), 'daily')}",
                                className="sales-chart__subtitle",
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    _mode_button(chart_id, m, label, ic, m == initial_mode)
                                    for m, label, ic in _MODES
                                ],
                                className="chart-toggle",
                                role="group",
                                **{"aria-label": "Chart type"},
                            ),
                            edit_button(chart["label"], chart_id, "sales"),
                        ],
                        className="sales-chart__actions",
                    ),
                ],
                className="sales-chart__header",
            ),
            # Legend swatches use CSS classes (chart-swatch--series-N) defined per
            # theme in chart.css, so they recolor with the theme without a callback.
            html.Ul(
                [
                    html.Li([html.Span(className=f"chart-swatch chart-swatch--series-{i}"), s["label"]])
                    for i, s in enumerate(sectors)
                ],
                className="chart-legend",
            ),
            html.Div(
                dcc.Graph(
                    id={"type": _GRAPH, "index": chart_id},
                    # Server-rendered first paint; the callback below re-renders it
                    # with the persisted theme as soon as the page loads.
                    figure=build_sales_figure(chart, chart_theme(DEFAULT_THEME), initial_mode),
                    config=GRAPH_CONFIG,
                    className="chart-graph",
                ),
                className="sales-chart__plot",
            ),
            dimension_list(chart["dimensions"], chart["dateRange"]),
        ],
        className="sales-chart",
    )


@callback(
    Output({"type": _MODE, "index": MATCH}, "data"),
    Output({"type": _MODE_BUTTON, "index": MATCH, "mode": ALL}, "aria-pressed"),
    Input({"type": _MODE_BUTTON, "index": MATCH, "mode": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def _select_mode(_clicks):
    """Toggle button click -> store the mode and update the pressed state of both buttons."""
    mode = ctx.triggered_id["mode"]
    pressed = ["true" if out["id"]["mode"] == mode else "false" for out in ctx.outputs_list[1]]
    return mode, pressed


@callback(
    Output({"type": _GRAPH, "index": MATCH}, "figure"),
    Input({"type": _MODE, "index": MATCH}, "data"),
    Input(THEME_STORE_ID, "data"),
    State({"type": _DATA, "index": MATCH}, "data"),
)
def _render(mode, theme_mode, chart):
    return build_sales_figure(chart, chart_theme(theme_mode), mode)
