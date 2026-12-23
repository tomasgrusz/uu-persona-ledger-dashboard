"""Pencil button in each card header (port of EditButton.tsx).

Opens the card's editor: the click is handled in ``card_editor.py``, which
matches the button by its pattern-matching ID.
"""

from dash import html

from .icons import icon


EDIT_BUTTON = "card-edit-button"


def edit_button(label: str, card_id: str, kind: str) -> html.Button:
    """``kind`` is the card kind ("kpi", "sales", "heatmap", "map"), part of the ID
    so each kind's editor callback only sees its own buttons."""
    return html.Button(
        icon("pencil"),
        id={"type": EDIT_BUTTON, "kind": kind, "index": card_id},
        type="button",
        title=f"Edit {label}",
        **{"aria-haspopup": "dialog"},
        className="edit-button",
        **{"aria-label": f"Edit {label}"},
    )
