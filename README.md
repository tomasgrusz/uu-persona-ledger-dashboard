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
