"""UI components. Each module mirrors one file in dashboard/src/components.

Components are plain functions that return Dash layout trees (the equivalent of
React function components). Interactive components also register their own
callbacks at import time with ``dash.callback``, keyed by pattern-matching IDs
so several instances can live on one page, like React components with props.
"""
