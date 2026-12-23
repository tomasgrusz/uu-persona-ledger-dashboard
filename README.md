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

[`dashboard/`](dashboard) is a [Dash](https://dash.plotly.com/) app with [Plotly](https://plotly.com/python/) charts and a dark/light theme. It reads the two parquet files from [Download the dataset](#download-the-dataset), so download them first.

### Run

From the repository root, using the virtualenv from [Setup](#setup):

```bash
. .venv/bin/activate
python -m pip install -r dashboard/requirements.txt
cd dashboard
python app.py            # http://127.0.0.1:8050
```

The first start parses the ~30M transactions and caches the result in `data/cache/` (about 30 seconds). Later starts read the cache in a couple of seconds. The cache is rebuilt automatically when the parquet files or the normalization code change.

Environment variables:

- `PORT` (default `8050`) and `DASH_DEBUG` (`1` by default; set `0` to turn off the dev tools and hot reload).
- `LEDGER_AS_OF` (default `2025-12-31`): the date the default card periods end on.
- `LEDGER_DATA_DIR` (default `data/`): where to read the parquet files from.

### Editing cards

Each card's pencil button opens an editor where you can change:

- **Title**, and what the card shows: the metric (spend, transactions, average transaction), the comparison (previous period, same period last year), whether change is a percent or an absolute amount, and the sales chart's interval (daily, weekly, monthly). Which options appear depends on the card.
- **Filters:** merchant types, income levels, regions and card present.
- **Period:** a rolling window (7/30/90/365 days), the last full month, quarter or year, or a custom date range, plus the date it ends on.

Edits are saved in the browser's localStorage, so they survive a reload. **Reset to defaults** in the editor restores a card's original settings. Each card's default settings are in `dashboard/src/data/config.py`.

### How the data is derived

- **Spend** is the sum of positive amounts. Card payments ("payment thank you", the negative rows) are left out.
- **Sectors:** `merchant_type` is free text with ~24k distinct values, so it is grouped into sectors (grocery, restaurants, gas stations, coffee shops, utilities, …) by the keyword rules in `dashboard/src/data/sectors.py`.
- **Location:** the dataset has no location column. Each user's state is inferred from their persona descriptions ("from Converse, TX", "a lifelong Atlanta Braves fan") by `dashboard/src/data/locations.py`. This covers about 70% of users and is a heuristic, so the Region filters and the state map are approximate.
- **Periods:** the ledger runs from 2024-01 to 2027-12, but users join throughout 2024 and drop out through 2027, so totals ramp up and tail off at both ends. The default `LEDGER_AS_OF` sits in the busiest stretch. Comparisons still pick up part of this churn: year-over-year changes lean negative because fewer users are active in late 2025 than in late 2024.
- **Heatmap:** bills and subscriptions logged at exactly midnight have no real time of day, so the heatmap leaves them out.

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
    ├── us_states.py        # state names, USPS codes, Census regions
    ├── data/               # parquet -> card data
    │   ├── sources.py      # load + cache the parquet files
    │   ├── sectors.py      # merchant_type -> sector rules
    │   ├── locations.py    # persona text -> state
    │   ├── config.py       # card settings: defaults, options, periods
    │   └── dashboard.py    # a card's numbers for its settings
    └── components/         # one module per dashboard component
        ├── card_editor.py  # card slots, edit dialog, re-rendering
        ├── kpi_card.py
        ├── sales_chart.py
        ├── activity_heatmap.py
        ├── state_sales_map.py
        ├── dimension_list.py
        ├── edit_button.py
        ├── theme_toggle.py
        └── icons.py
```
