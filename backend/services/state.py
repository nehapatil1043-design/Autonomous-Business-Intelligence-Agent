"""In-memory dataset registry (swap for Redis/DB in a multi-user deployment) + helpers."""
from __future__ import annotations
import uuid
import numpy as np, pandas as pd
from utils.data_access import load_tables, parse_dates

_DATASETS: dict[str, dict] = {}

def get_dataset(dataset_id: str = "default") -> dict:
    if dataset_id == "default" and "default" not in _DATASETS: _DATASETS["default"] = dict(tables=load_tables(), cleaned=True, name="Synthetic retail dataset")
    if dataset_id not in _DATASETS: raise KeyError(dataset_id)
    return _DATASETS[dataset_id]

def register(tables: dict, name="upload", cleaned=False) -> str:
    did = uuid.uuid4().hex[:10]; _DATASETS[did] = dict(tables=tables, cleaned=cleaned, name=name); return did

def df_json(df: pd.DataFrame, limit: int | None = 500) -> list[dict]:
    d = df.head(limit).copy() if limit else df.copy()
    for c in d.columns:
        if pd.api.types.is_datetime64_any_dtype(d[c]): d[c] = d[c].dt.strftime("%Y-%m-%d")
        elif isinstance(d[c].dtype, pd.CategoricalDtype): d[c] = d[c].astype(str)
    return d.replace([np.inf, -np.inf], np.nan).astype(object).where(d.notna(), None).to_dict("records")

def clean_json(o):
    if isinstance(o, dict): return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean_json(v) for v in o]
    if isinstance(o, pd.DataFrame): return df_json(o)
    if isinstance(o, (pd.Timestamp,)): return o.isoformat()
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray): return clean_json(o.tolist())
    return o
