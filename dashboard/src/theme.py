"""Chart colors per theme (port of ``dashboard/src/theme.ts``).

CSS handles everything outside the plots through the ``--*`` custom properties
in ``assets/index.css``. Plotly figures are rendered from Python and can't read
CSS variables, so the same tokens are repeated here as hex values. Keep the two
in sync.

React passes the theme down through a ``ThemeContext``. In Dash the active
theme lives in a ``dcc.Store`` (see ``components/theme_toggle.py``), and every
figure callback takes it as an ``Input`` and looks up its palette with
:func:`chart_theme`.
"""

import math
from dataclasses import dataclass
from typing import Literal

ThemeMode = Literal["dark", "light"]

DEFAULT_THEME: ThemeMode = "dark"

FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', sans-serif"


@dataclass(frozen=True)
class ChangeBin:
    # Inclusive lower bound; each bin covers [min, next bin's min).
    min: float
    color: str


@dataclass(frozen=True)
class ChartTheme:
    surface: str
    surface_2: str  # tooltip background (CSS --surface-2)
    grid: str
    text_primary: str
    text_secondary: str
    text_muted: str
    cursor_fill: str
    # Categorical slots, assigned in fixed order (never cycled): a sector keeps
    # its color no matter which other sectors are shown.
    series: tuple[str, ...]
    # Sequential blue ramp, low -> high; low values sit closest to the surface.
    sequential: tuple[str, ...]
    # Diverging red <-> green scale for percent change, with a neutral middle.
    # Stronger shades mean bigger changes.
    change_bins: tuple[ChangeBin, ...]


_BLUE_RAMP = ("#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#104281")

CHART_THEMES: dict[ThemeMode, ChartTheme] = {
    "dark": ChartTheme(
        surface="#1a1a19",
        surface_2="#262624",
        grid="#2e2e2b",
        text_primary="#f0efec",
        text_secondary="#c3c2b7",
        text_muted="#8f8e86",
        cursor_fill="#262624",
        series=("#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"),
        sequential=tuple(reversed(_BLUE_RAMP)),
        change_bins=(
            ChangeBin(-math.inf, "#e5484d"),
            ChangeBin(-10, "#a83a3c"),
            ChangeBin(-5, "#5e2a2b"),
            ChangeBin(-1, "#383835"),
            ChangeBin(1, "#24502f"),
            ChangeBin(5, "#2f8a45"),
            ChangeBin(10, "#46c25f"),
        ),
    ),
    "light": ChartTheme(
        surface="#fcfcfb",
        surface_2="#f0efec",
        grid="#e1e0d9",
        text_primary="#0b0b0b",
        text_secondary="#52514e",
        text_muted="#6f6e69",
        cursor_fill="#f0efec",
        series=("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"),
        sequential=_BLUE_RAMP,
        change_bins=(
            ChangeBin(-math.inf, "#c62f34"),
            ChangeBin(-10, "#e8797b"),
            ChangeBin(-5, "#f6c3c3"),
            ChangeBin(-1, "#e8e7e2"),
            ChangeBin(1, "#c3e8c9"),
            ChangeBin(5, "#5fbf70"),
            ChangeBin(10, "#1f8a37"),
        ),
    ),
}


def chart_theme(mode: str | None) -> ChartTheme:
    """Palette for a theme mode; unknown/missing values fall back to dark."""
    return CHART_THEMES.get(mode, CHART_THEMES[DEFAULT_THEME])  # type: ignore[arg-type]


def change_bin_index(change: float, bins: tuple[ChangeBin, ...]) -> int:
    """Index of the bin a percent change falls into."""
    return max(i for i, b in enumerate(bins) if change >= b.min)


def color_for_change(change: float, bins: tuple[ChangeBin, ...]) -> str:
    return bins[change_bin_index(change, bins)].color


def discrete_colorscale(colors: tuple[str, ...]) -> list[list]:
    """Stepped Plotly colorscale: each color fills an equal band of [0, 1].

    Plotly interpolates colorscales; repeating every color at both ends of its
    band gives hard edges, which matches the React binned (not gradient) colors.
    """
    n = len(colors)
    scale: list[list] = []
    for i, color in enumerate(colors):
        scale.append([i / n, color])
        scale.append([(i + 1) / n, color])
    return scale


def base_layout(theme: ChartTheme) -> dict:
    """Layout shared by every figure: transparent background, theme fonts, tooltip style."""
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_FAMILY, size=12, color=theme.text_muted),
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=False,  # legends are HTML, as in the React app
        # Mirrors .chart-tooltip in chart.css.
        hoverlabel=dict(
            bgcolor=theme.surface_2,
            bordercolor=theme.grid,
            font=dict(family=FONT_FAMILY, size=12, color=theme.text_primary),
            align="left",
        ),
    )


# Plotly modebar/zoom is noise on a dashboard tile; the React charts are not zoomable either.
GRAPH_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False}

# ID of the dcc.Store that holds the active ThemeMode: Dash's equivalent of
# React's ThemeContext. Chart callbacks list it as an Input.
THEME_STORE_ID = "theme-store"
