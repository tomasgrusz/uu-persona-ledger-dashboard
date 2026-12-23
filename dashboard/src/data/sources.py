"""Load the PersonaLedger parquet files (see ``data/fetch-data.py``) into tidy DataFrames.

Parsing is slow: ``transactions.parquet`` has ~30M rows of string timestamps and
free-text merchant types, and inferring states from persona text runs regexes
over every persona. Both parsed tables are cached under ``data/cache/`` and
rebuilt whenever the source file or the code that derives them
(``sectors.py``, ``locations.py``, this file) changes, so restarts are fast.

Set ``LEDGER_DATA_DIR`` to read the parquet files from another folder.
"""

import hashlib
import logging
import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ..us_states import STATE_REGIONS
from . import locations, sectors

log = logging.getLogger(__name__)

DATA_DIR = Path(os.environ.get("LEDGER_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))
TRANSACTIONS_PATH = DATA_DIR / "transactions.parquet"
PERSONAS_PATH = DATA_DIR / "personas.parquet"
CACHE_DIR = DATA_DIR / "cache"

_CACHE_KEY = b"ledger_cache_key"

# The ledger's card_present_or_not values, normalized. Everything else
# ("none", "n/a", "", ...) is unknown.
_CARD_PRESENT = {"yes": True, "no": False, "online": False, "phone": False}

# Persona texts that say where someone lives. travel/arts/culinary personas are
# left out: they mostly name places people visit or admire ("the vibrant
# streets of New Orleans").
_HOME_TEXT_COLUMNS = ["persona", "professional_persona", "sports_persona", "career_goals_and_ambitions"]


def _cached_table(name: str, source: Path, build: Callable[[], pa.Table]) -> pa.Table:
    """``build()``'s table, read from ``CACHE_DIR/name.parquet`` while it's still valid."""
    if not source.exists():
        raise FileNotFoundError(f"{source} not found. Download the dataset first: python data/fetch-data.py")

    stat = source.stat()
    digest = hashlib.sha256(f"{stat.st_size}|{stat.st_mtime_ns}".encode())
    for module in (sectors, locations):
        digest.update(Path(module.__file__).read_bytes())
    digest.update(Path(__file__).read_bytes())
    key = digest.hexdigest().encode()

    cache_path = CACHE_DIR / f"{name}.parquet"
    if cache_path.exists() and (pq.read_schema(cache_path).metadata or {}).get(_CACHE_KEY) == key:
        return pq.read_table(cache_path)

    log.warning("Building %s cache from %s (one-off)...", name, source)
    table = build()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    pq.write_table(table.replace_schema_metadata({_CACHE_KEY: key}), tmp)
    tmp.replace(cache_path)
    return table


def _build_transactions() -> pa.Table:
    """Parse the raw ledger into: user_id, ts, sector, card_present, amount."""
    raw = pq.read_table(
        TRANSACTIONS_PATH,
        columns=["user_id", "timestamp", "merchant_type", "card_present_or_not", "amount"],
    )

    # ~24k distinct merchant types: classify each distinct value once, then
    # remap the dictionary codes instead of touching 30M strings.
    merchant = raw["merchant_type"].combine_chunks().dictionary_encode()
    per_merchant = [sectors.sector_for(m) for m in merchant.dictionary.to_pylist()]
    names = sorted(set(per_merchant))
    codes = np.array([names.index(s) for s in per_merchant], dtype=np.int8)
    sector = pa.DictionaryArray.from_arrays(pa.array(codes[merchant.indices.to_numpy()]), pa.array(names))

    card = raw["card_present_or_not"].combine_chunks().dictionary_encode()
    card_values = [_CARD_PRESENT.get((v or "").strip().lower()) for v in card.dictionary.to_pylist()]
    card_present = pc.take(pa.array(card_values, type=pa.bool_()), card.indices)

    return pa.table(
        {
            "user_id": pc.cast(raw["user_id"], pa.int32()),
            "ts": pc.strptime(raw["timestamp"], format="%Y-%m-%d %H:%M:%S", unit="s"),
            "sector": sector,
            "card_present": card_present,
            "amount": raw["amount"],
        }
    )


def _build_personas() -> pa.Table:
    raw = pd.read_parquet(PERSONAS_PATH, columns=["income_level", *_HOME_TEXT_COLUMNS])
    text = raw[_HOME_TEXT_COLUMNS].fillna("").agg(" ".join, axis=1)
    return pa.table(
        {
            "user_id": pa.array(raw.index, type=pa.int32()),
            "income_level": pa.array(raw["income_level"]),
            "state": pa.array(text.map(locations.infer_state), type=pa.string()),
        }
    )


@lru_cache(maxsize=1)
def load_transactions() -> pd.DataFrame:
    """All ledger rows, payments included (negative ``amount``, sector ``payment``).

    ``card_present`` is a nullable boolean (missing when the ledger doesn't say).
    """
    table = _cached_table("transactions", TRANSACTIONS_PATH, _build_transactions)
    return table.to_pandas(types_mapper={pa.bool_(): pd.BooleanDtype()}.get)


@lru_cache(maxsize=1)
def load_personas() -> pd.DataFrame:
    """Indexed by user_id: income_level, state (USPS code, inferred; may be missing), region."""
    personas = _cached_table("personas", PERSONAS_PATH, _build_personas).to_pandas().set_index("user_id")
    personas["region"] = personas["state"].map(STATE_REGIONS)
    return personas
