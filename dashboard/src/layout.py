"""Page layout (port of App.tsx).

4x4 grid: KPI cards stack in column 1 with the 3x2 sales chart beside them;
the 2x2 heatmap and 2x2 state map share rows 3-4 (see assets/index.css).
"""

from dash import dcc, html

from .components.card_editor import card_slot
from .components.theme_toggle import theme_toggle
from .data.dashboard import card_ids
from .theme import DEFAULT_THEME, THEME_STORE_ID


def create_layout() -> html.Div:

    return html.Div(
        [
            # App-wide theme state (React: useState + ThemeContext + localStorage).
            # storage_type="local" persists the choice across visits.
            dcc.Store(id=THEME_STORE_ID, storage_type="local", data=DEFAULT_THEME),
            html.Main(
                html.Div(
                    # One slot per card: the card, its editable config and its editor.
                    [card_slot(card_id) for card_id in card_ids()],
                    className="dashboard-grid",
                )
            ),
            theme_toggle(),
        ]
    )
