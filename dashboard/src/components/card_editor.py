"""Per-card editor: change a card's title, filters and period, then re-render it.

Each card on the page sits in a ``card_slot``:

- a ``dcc.Store`` with the card's :class:`~src.types.CardConfig`, kept in
  localStorage so edits survive reloads,
- the card itself (``card-body``), re-rendered whenever the config changes,
- a modal editor, opened by the pencil button in the card's header.

Changes are only saved on Apply; Cancel, the close button, the backdrop and
Escape (``assets/card_editor.js``) discard them. "Reset to defaults" refills the
form with the card's original settings, still to be applied.

All IDs are pattern-matching dicts ``{"type", "kind", "index"}`` where index is
the card id. Callbacks are registered once per card kind (kind is a literal in
their IDs) because each kind has its own fields and renderer.
"""

from collections.abc import Callable

from dash import MATCH, Input, Output, State, callback, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

from ..data.config import (
    CARD_PRESENT_OPTIONS,
    COMPARISON_OPTIONS,
    DATA_END,
    DATA_START,
    INCOME_OPTIONS,
    INTERVAL_OPTIONS,
    MAX_CHART_SECTORS,
    METRIC_LABELS,
    PERIOD_OPTIONS,
    REGION_OPTIONS,
    SECTOR_OPTIONS,
    card_kind,
    default_config,
    normalize_config,
    resolve_period,
)
from ..data.dashboard import card_data
from ..types import CardConfig, CardKind
from .activity_heatmap import activity_heatmap
from .edit_button import EDIT_BUTTON
from .icons import icon
from .kpi_card import kpi_card
from .sales_chart import LINE, SALES_MODE_STORE, sales_chart
from .state_sales_map import state_sales_map

# --- IDs -----------------------------------------------------------------------

CONFIG = "card-config"
BODY = "card-body"
EDITOR = "card-editor"
BACKDROP = "card-editor-backdrop"
CLOSE = "card-editor-close"
CANCEL = "card-editor-cancel"
APPLY = "card-editor-apply"
RESET = "card-editor-reset"
ERROR = "card-editor-error"
FIELD = "card-editor-field"
ROW = "card-editor-row"


def _id(type_: str, kind: str, index, **extra) -> dict:
    return {"type": type_, "kind": kind, "index": index, **extra}


# --- fields ----------------------------------------------------------------------

# Field name -> the component props that hold its value.
FIELD_PROPS: dict[str, tuple[str, ...]] = {
    "label": ("value",),
    "metric": ("value",),
    "interval": ("value",),
    "comparison": ("value",),
    "delta_format": ("value",),
    "sectors": ("value",),
    "income_levels": ("value",),
    "regions": ("value",),
    "card_present": ("value",),
    "period_preset": ("value",),
    "period_end": ("date",),
    "period_range": ("start_date", "end_date"),
}

_FILTERS = ["sectors", "income_levels", "regions", "card_present"]
_PERIOD = ["period_preset", "period_end", "period_range"]

# Which fields each kind's editor shows, in order.
KIND_FIELDS: dict[CardKind, list[str]] = {
    "kpi": ["label", "metric", "comparison", "delta_format", *_FILTERS, *_PERIOD],
    "sales": ["label", "interval", *_FILTERS, *_PERIOD],
    "heatmap": ["label", "metric", *_FILTERS, *_PERIOD],
    "map": ["label", "comparison", *_FILTERS, *_PERIOD],
}

_METRICS: dict[CardKind, list[str]] = {
    "kpi": ["spend", "transactions", "avg_ticket"],
    "heatmap": ["transactions", "spend"],
}

_SECTIONS = [
    ("Display", ["label", "metric", "interval", "comparison", "delta_format"]),
    ("Filters", _FILTERS),
    ("Period", _PERIOD),
]


def _dropdown(field: str, kind: str, card_id: str, options: list[dict], **kwargs) -> dcc.Dropdown:
    return dcc.Dropdown(
        id=_id(FIELD, kind, card_id, field=field),
        options=options,
        clearable=kwargs.pop("clearable", False),
        searchable=kwargs.pop("searchable", False),
        className="card-editor__dropdown",
        **kwargs,
    )


def _radio(field: str, kind: str, card_id: str, options: list[dict]) -> dcc.RadioItems:
    return dcc.RadioItems(
        id=_id(FIELD, kind, card_id, field=field),
        options=options,
        inline=True,
        className="card-editor__segmented",
    )


def _date_props() -> dict:
    return dict(
        min_date_allowed=DATA_START,
        max_date_allowed=DATA_END,
        display_format="MMM D, YYYY",
        first_day_of_week=1,
        className="card-editor__date",
    )


def _control(field: str, kind: CardKind, card_id: str):
    """The input component for one field."""
    if field == "label":
        return dcc.Input(
            id=_id(FIELD, kind, card_id, field=field),
            type="text",
            maxLength=80,
            debounce=False,
            className="card-editor__input",
        )
    if field == "metric":
        return _radio(field, kind, card_id, [{"label": METRIC_LABELS[m], "value": m} for m in _METRICS[kind]])
    if field == "interval":
        return _radio(field, kind, card_id, INTERVAL_OPTIONS)
    if field == "comparison":
        # The map always shows a change, so "None" isn't offered there.
        options = [o for o in COMPARISON_OPTIONS if kind != "map" or o["value"] != "none"]
        return _dropdown(field, kind, card_id, options)
    if field == "delta_format":
        return _radio(
            field,
            kind,
            card_id,
            [{"label": "Percent", "value": "percent"}, {"label": "Absolute", "value": "absolute"}],
        )
    if field == "sectors":
        placeholder = "Choose up to 8 sectors" if kind == "sales" else "All merchant types"
        return _dropdown(field, kind, card_id, SECTOR_OPTIONS, multi=True, clearable=True, placeholder=placeholder)
    if field == "income_levels":
        return _dropdown(field, kind, card_id, INCOME_OPTIONS, multi=True, clearable=True, placeholder="All income levels")
    if field == "regions":
        return _dropdown(field, kind, card_id, REGION_OPTIONS, multi=True, clearable=True, placeholder="All regions")
    if field == "card_present":
        return _radio(field, kind, card_id, CARD_PRESENT_OPTIONS)
    if field == "period_preset":
        return _dropdown(field, kind, card_id, PERIOD_OPTIONS)
    if field == "period_end":
        return dcc.DatePickerSingle(id=_id(FIELD, kind, card_id, field=field), **_date_props())
    if field == "period_range":
        return dcc.DatePickerRange(id=_id(FIELD, kind, card_id, field=field), **_date_props())
    raise ValueError(field)


_FIELD_LABELS = {
    "label": "Title",
    "metric": "Metric",
    "interval": "Interval",
    "comparison": "Compare with",
    "delta_format": "Show change as",
    "sectors": "Merchant types",
    "income_levels": "Income levels",
    "regions": "Regions",
    "card_present": "Card",
    "period_preset": "Period",
    "period_end": "Ending on",
    "period_range": "Dates",
}

_FIELD_HINTS = {
    "regions": "Inferred from persona descriptions; covers about 70% of users.",
    "period_end": "Rolling and calendar periods count back from this date.",
}


def _field(field: str, kind: CardKind, card_id: str) -> html.Div:
    hint = _FIELD_HINTS.get(field)
    if field == "sectors" and kind == "sales":
        hint = f"One line or bar series per sector, up to {MAX_CHART_SECTORS}."
    return html.Div(
        [
            html.Span(_FIELD_LABELS[field], className="card-editor__label"),
            _control(field, kind, card_id),
            html.Span(hint, className="card-editor__hint") if hint else None,
        ],
        id=_id(ROW, kind, card_id, field=field),
        className="card-editor__field",
        role="group",
        **{"aria-label": _FIELD_LABELS[field]},
    )


def _editor(card_id: str, kind: CardKind) -> html.Div:
    fields = KIND_FIELDS[kind]
    sections = [
        html.Fieldset(
            [html.Legend(title, className="card-editor__section-title")]
            + [_field(f, kind, card_id) for f in names if f in fields],
            className="card-editor__section",
        )
        for title, names in _SECTIONS
        if any(f in fields for f in names)
    ]
    return html.Div(
        [
            html.Div(id=_id(BACKDROP, kind, card_id), className="card-editor__backdrop"),
            html.Section(
                [
                    html.Header(
                        [
                            html.H2("Edit card", className="card-editor__title"),
                            html.Button(
                                icon("close"),
                                id=_id(CLOSE, kind, card_id),
                                type="button",
                                className="card-editor__close",
                                title="Close",
                                **{"aria-label": "Close without saving"},
                            ),
                        ],
                        className="card-editor__header",
                    ),
                    html.Div(sections, className="card-editor__body"),
                    html.P(id=_id(ERROR, kind, card_id), className="card-editor__error", role="alert"),
                    html.Footer(
                        [
                            html.Button(
                                "Reset to defaults",
                                id=_id(RESET, kind, card_id),
                                type="button",
                                className="card-editor__button card-editor__button--quiet",
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Cancel",
                                        id=_id(CANCEL, kind, card_id),
                                        type="button",
                                        className="card-editor__button card-editor__cancel",
                                    ),
                                    html.Button(
                                        "Apply",
                                        id=_id(APPLY, kind, card_id),
                                        type="button",
                                        className="card-editor__button card-editor__button--primary",
                                    ),
                                ],
                                className="card-editor__footer-actions",
                            ),
                        ],
                        className="card-editor__footer",
                    ),
                ],
                className="card-editor__dialog",
                role="dialog",
                **{"aria-modal": "true", "aria-label": "Edit card"},
            ),
        ],
        id=_id(EDITOR, kind, card_id),
        className="card-editor",
        hidden=True,
    )


# --- config <-> form values ----------------------------------------------------


def _form_values(config: CardConfig, kind: CardKind) -> list:
    """Values for every (field, prop) of the kind's editor, in KIND_FIELDS order."""
    period = config["period"]
    start, end = resolve_period(period)
    by_field = {
        "label": [config["label"]],
        "metric": [config["metric"] if config["metric"] in _METRICS.get(kind, []) else "spend"],
        "interval": [config["interval"]],
        "comparison": [config["comparison"]],
        "delta_format": [config["delta_format"]],
        "sectors": [config["sectors"]],
        "income_levels": [config["income_levels"]],
        "regions": [config["regions"]],
        "card_present": [config["card_present"]],
        "period_preset": [period["preset"]],
        "period_end": [period["end"]],
        # Prefilled with the current period's dates, so switching to
        # "Custom range" starts from what the card shows.
        "period_range": [start.isoformat(), end.isoformat()],
    }
    return [v for f in KIND_FIELDS[kind] for v in by_field[f]]


def _read_form(values: list, kind: CardKind) -> dict[str, list]:
    it = iter(values)
    return {f: [next(it) for _ in FIELD_PROPS[f]] for f in KIND_FIELDS[kind]}


def _config_from_form(form: dict[str, list], base: CardConfig, kind: CardKind) -> tuple[dict, str | None]:
    """A raw config from the form (normalized by the caller) and an error message, if any."""
    config: dict = {**base}
    for field in ("label", "metric", "interval", "comparison", "delta_format", *_FILTERS):
        if field in form:
            config[field] = form[field][0]

    preset = form["period_preset"][0]
    if preset == "custom":
        start, end = form["period_range"]
        if not start or not end:
            return config, "Pick both a start and an end date."
        config["period"] = {"preset": "custom", "start": start[:10], "end": end[:10]}
    else:
        end = form["period_end"][0]
        if not end:
            return config, "Pick the date the period ends on."
        config["period"] = {"preset": preset, "end": end[:10]}

    if not str(config.get("label") or "").strip():
        return config, "Give the card a title."
    if kind == "sales":
        count = len(config["sectors"] or [])
        if not count:
            return config, "Choose at least one merchant type to chart."
        if count > MAX_CHART_SECTORS:
            return config, f"The chart has room for {MAX_CHART_SECTORS} merchant types; remove {count - MAX_CHART_SECTORS}."
    return config, None


# --- slot ----------------------------------------------------------------------

_RENDERERS: dict[CardKind, Callable[..., html.Article]] = {
    "kpi": lambda data, _mode=None: kpi_card(data),
    "sales": lambda data, mode=None: sales_chart(data, mode or LINE),
    "heatmap": lambda data, _mode=None: activity_heatmap(data),
    "map": lambda data, _mode=None: state_sales_map(data),
}


def card_slot(card_id: str) -> html.Div:
    """A grid cell: the card (rendered from its default config), its config store and its editor.

    A config saved in the browser replaces the default as soon as the page loads.
    """
    kind = card_kind(card_id)
    return html.Div(
        [
            dcc.Store(id=_id(CONFIG, kind, card_id), storage_type="local", data=default_config(card_id)),
            html.Div(
                _RENDERERS[kind](card_data(card_id)),
                id=_id(BODY, kind, card_id),
                className="card-slot__body",
            ),
            _editor(card_id, kind),
        ],
        className=f"card-slot card-slot--{kind}",
    )


# --- callbacks -----------------------------------------------------------------


def _register(kind: CardKind) -> None:
    deps = [(f, prop) for f in KIND_FIELDS[kind] for prop in FIELD_PROPS[f]]

    def field_id(f: str) -> dict:
        return _id(FIELD, kind, MATCH, field=f)

    @callback(
        Output(_id(EDITOR, kind, MATCH), "hidden"),
        Output(_id(CONFIG, kind, MATCH), "data"),
        Output(_id(ERROR, kind, MATCH), "children"),
        *[Output(field_id(f), prop) for f, prop in deps],
        Input({"type": EDIT_BUTTON, "kind": kind, "index": MATCH}, "n_clicks"),
        Input(_id(CLOSE, kind, MATCH), "n_clicks"),
        Input(_id(CANCEL, kind, MATCH), "n_clicks"),
        Input(_id(BACKDROP, kind, MATCH), "n_clicks"),
        Input(_id(RESET, kind, MATCH), "n_clicks"),
        Input(_id(APPLY, kind, MATCH), "n_clicks"),
        Input(field_id("label"), "n_submit"),
        State(_id(CONFIG, kind, MATCH), "data"),
        *[State(field_id(f), prop) for f, prop in deps],
        prevent_initial_call=True,
    )
    def _edit(*args):
        # The pencil button is re-created on every re-render; ignore its
        # appearance (n_clicks None) and react to real clicks only.
        if not ctx.triggered or not ctx.triggered[0]["value"]:
            raise PreventUpdate
        card_id = ctx.triggered_id["index"]
        action = ctx.triggered_id["type"]
        stored, values = args[7], list(args[8:])
        unchanged = [no_update] * len(deps)

        if action == EDIT_BUTTON:
            config = normalize_config(card_id, stored)
            return False, no_update, "", *_form_values(config, kind)
        if action in (CLOSE, CANCEL, BACKDROP):
            return True, no_update, "", *unchanged
        if action == RESET:
            return False, no_update, "", *_form_values(default_config(card_id), kind)

        # Apply (button or Enter in the title field).
        base = normalize_config(card_id, stored)
        raw, error = _config_from_form(_read_form(values, kind), base, kind)
        if error:
            return False, no_update, error, *unchanged
        return True, normalize_config(card_id, raw), "", *unchanged

    # Keep the chart's line/bar choice across re-renders.
    sales_mode = [State({"type": SALES_MODE_STORE, "index": MATCH}, "data")] if kind == "sales" else []

    @callback(
        Output(_id(BODY, kind, MATCH), "children"),
        Input(_id(CONFIG, kind, MATCH), "data"),
        *sales_mode,
    )
    def _render(config, mode=None):
        card_id = ctx.outputs_list["id"]["index"]
        clean = normalize_config(card_id, config)
        # On page load the server already rendered the defaults.
        if ctx.triggered_id is None and clean == default_config(card_id):
            raise PreventUpdate
        return _RENDERERS[kind](card_data(card_id, clean), mode)

    # Show "Ending on" for rolling/calendar periods and the range picker for custom ones.
    @callback(
        Output(_id(ROW, kind, MATCH, field="period_end"), "hidden"),
        Output(_id(ROW, kind, MATCH, field="period_range"), "hidden"),
        Input(field_id("period_preset"), "value"),
    )
    def _period_rows(preset):
        custom = preset == "custom"
        return custom, not custom


for _kind in KIND_FIELDS:
    _register(_kind)

