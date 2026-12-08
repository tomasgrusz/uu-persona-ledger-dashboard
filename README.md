# Persona Ledger Dashboard

[Dataset](https://huggingface.co/datasets/capitalone/PersonaLedger) provided by Capital One. The dataset contains a ledger of financial transactions, including information about the transaction amount, date, and category.<small>[BibTex](https://openreview.net/forum?id=YPfSfqVedI)</small>

## Setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

## Download the dataset

```bash
python data/fetch-data.py
```

This downloads the two parquet files directly into the `data/` directory.

## Dashboard

[`dashboard/`](dashboard) is a [Dash](https://dash.plotly.com/) app with [Plotly](https://plotly.com/python/) charts and a dark/light theme. For now it shows mock data from `dashboard/src/data/mock.json`.

### Run

From the repository root, using the virtualenv from [Setup](#setup):

```bash
. .venv/bin/activate
python -m pip install -r dashboard/requirements.txt
cd dashboard
python app.py            # http://127.0.0.1:8050
```

Environment variables: `PORT` (default `8050`) and `DASH_DEBUG` (`1` by default; set `0` to turn off the dev tools and hot reload).

### Structure

```
dashboard/
├── app.py                  # entry point: Dash app + HTML shell
├── assets/                 # CSS, served automatically by Dash
├── requirements.txt
└── src/
    ├── layout.py           # page grid + theme store
    ├── types.py            # TypedDicts for the data
    ├── formatting.py       # number/date formatting
    ├── theme.py            # chart palettes + shared Plotly layout
    ├── data/mock.json      # mock data
    └── components/         # one module per dashboard component
        ├── kpi_card.py
        ├── sales_chart.py
        ├── activity_heatmap.py
        ├── state_sales_map.py
        ├── dimension_list.py
        ├── edit_button.py
        ├── theme_toggle.py
        └── icons.py
```
