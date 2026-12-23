"""Entry point (port of main.tsx): creates the Dash app and serves it.

Run from this folder:  python app.py   ->  http://127.0.0.1:8050
"""

import os

from dash import Dash

from src.layout import create_layout

app = Dash(
    __name__,
    title="Persona Ledger Dashboard",
    # Every .css file in ./assets is served and linked automatically by Dash.
    assets_folder="assets",
)

# Same shell as dashboard/index.html. data-theme="dark" is set up front so the
# first paint uses the default theme; the theme_toggle clientside callback then
# applies the persisted choice.
app.index_string = """<!DOCTYPE html>
<html lang="en" data-theme="dark">
  <head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
  </head>
  <body>
    {%app_entry%}
    <footer>
      {%config%}
      {%scripts%}
      {%renderer%}
    </footer>
  </body>
</html>"""

# A function (not a prebuilt tree), evaluated per page load. Cards render from
# their default settings; settings a user saved in the editor replace them once
# the page loads (src/components/card_editor.py).
app.layout = create_layout

# Exposed for production WSGI servers, e.g. `gunicorn app:server`.
server = app.server

if __name__ == "__main__":
    app.run(
        debug=os.environ.get("DASH_DEBUG", "1") == "1",
        port=int(os.environ.get("PORT", "8050")),
    )
