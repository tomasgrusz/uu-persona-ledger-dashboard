"""Pencil button in each card header (port of EditButton.tsx).

Like the React version it is a placeholder: there is no edit flow yet, so no
callback is attached.
"""

from dash import html

from .icons import icon


def edit_button(label: str) -> html.Button:
    return html.Button(
        icon("pencil"),
        type="button",
        className="edit-button",
        **{"aria-label": f"Edit {label}"},
    )
