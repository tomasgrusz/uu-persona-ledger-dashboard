"""Floating dark/light switch (port of ThemeToggle.tsx + the theme effect in App.tsx).

State: the mode lives in a ``dcc.Store`` with ``storage_type="local"``
(declared in ``layout.py``), which persists it in localStorage like the React
app did.

Both callbacks are clientside (JavaScript in the browser). Flipping the theme
and setting ``<html data-theme>`` touch only the browser, so a server round
trip would only add latency. The charts react to the store separately, through
their own server callbacks.
"""

from dash import Input, Output, State, clientside_callback, html

from ..theme import DEFAULT_THEME, THEME_STORE_ID
from .icons import icon

TOGGLE_ID = "theme-toggle"


def _switch_label(mode: str) -> str:
    return f"Switch to {'light' if mode == 'dark' else 'dark'} mode"


def theme_toggle() -> html.Button:
    label = _switch_label(DEFAULT_THEME)
    # The icon (sun in dark mode, moon in light) is swapped by CSS based on
    # <html data-theme>, so no callback has to re-render it.
    return html.Button(
        icon("theme"),
        id=TOGGLE_ID,
        type="button",
        className="theme-toggle",
        title=label,
        **{"aria-label": label},
    )


# Click -> flip the stored mode.
clientside_callback(
    """
    function (_nClicks, mode) {
        return mode === 'light' ? 'dark' : 'light';
    }
    """,
    Output(THEME_STORE_ID, "data"),
    Input(TOGGLE_ID, "n_clicks"),
    State(THEME_STORE_ID, "data"),
    prevent_initial_call=True,
)

# Stored mode -> <html data-theme> (drives every CSS token) + button label.
# Runs on page load too, which restores the persisted mode.
clientside_callback(
    """
    function (mode) {
        mode = mode === 'light' ? 'light' : 'dark';
        document.documentElement.dataset.theme = mode;
        const label = 'Switch to ' + (mode === 'dark' ? 'light' : 'dark') + ' mode';
        return [label, label];
    }
    """,
    Output(TOGGLE_ID, "title"),
    Output(TOGGLE_ID, "aria-label"),
    Input(THEME_STORE_ID, "data"),
)
