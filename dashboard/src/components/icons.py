"""Inline icons.

Dash's ``html`` module has no SVG elements, so the React SVG icons are drawn
as CSS masks (see ``assets/icons.css``). The mask is filled with
``currentColor``, so icons follow the text color for hover and theme changes
just like ``stroke="currentColor"`` did in React.
"""

from dash import html


def icon(name: str, class_name: str = "") -> html.Span:
    """Render a decorative icon, e.g. ``icon("pencil")``. Hidden from screen readers."""
    return html.Span(className=f"icon icon--{name} {class_name}".strip(), **{"aria-hidden": "true"})
