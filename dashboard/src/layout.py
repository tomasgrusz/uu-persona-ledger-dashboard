"""Page layout (port of App.tsx).

4x4 grid: KPI cards stack in column 1 with the 3x2 sales chart beside them;
the 2x2 heatmap and 2x2 state map share rows 3-4 (see assets/index.css).
"""

from dash import dcc, html

from .components.activity_heatmap import activity_heatmap
from .components.kpi_card import kpi_card
from .components.sales_chart import sales_chart
from .components.state_sales_map import state_sales_map
from .components.theme_toggle import theme_toggle
from .data.dashboard import load_dashboard
from .theme import DEFAULT_THEME, THEME_STORE_ID
from .types import ActivityHeatmapData, KpiCardData, SalesChartData, StateSalesMapData


def create_layout() -> html.Div:
    data = load_dashboard()
    kpi_cards: list[KpiCardData] = data["kpiCards"]
    sales: SalesChartData = data["salesChart"]
    heatmap: ActivityHeatmapData = data["activityHeatmap"]
    state_map: StateSalesMapData = data["stateSalesMap"]

    return html.Div(
        [
            # App-wide theme state (React: useState + ThemeContext + localStorage).
            # storage_type="local" persists the choice across visits.
            dcc.Store(id=THEME_STORE_ID, storage_type="local", data=DEFAULT_THEME),
            html.Main(
                html.Div(
                    [kpi_card(card) for card in kpi_cards]
                    + [sales_chart(sales), activity_heatmap(heatmap), state_sales_map(state_map)],
                    className="dashboard-grid",
                )
            ),
            theme_toggle(),
        ]
    )
