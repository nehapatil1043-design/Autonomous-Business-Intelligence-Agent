"""Agent 2 – Data Cleaning. Detects and fixes duplicates, missing values, wrong types, inconsistent labels and impossible values; produces a quality report.
Rules are declarative (utils/schema.py). Every change is counted so nothing is silently altered."""
from __future__ import annotations
import numpy as np, pandas as pd
from utils.schema import TABLE_SPECS

def _issues(df: pd.DataFrame, spec: dict) -> int:
    n = int(df.isna().sum().sum()) + int(df.duplicated().sum()) * df.shape[1]
    return n

def quality_score(df, spec) -> float:
    cells = max(df.size, 1); return round(100 * max(0.0, 1 - _issues(df, spec) / cells), 2)

def clean_table(df: pd.DataFrame, table: str, strict: bool = False) -> tuple[pd.DataFrame, dict]:
    spec = TABLE_SPECS[table]; df = df.copy(); rep = dict(rows_in=len(df), quality_score_before=None, actions=[], issues={})
    def note(k, n, action=None):
        if n: rep["issues"][k] = rep["issues"].get(k, 0) + int(n); rep["actions"].append(action or k)
    for c in df.select_dtypes(include=["object", "string"]).columns: df[c] = df[c].astype("object").map(lambda v: v.strip() if isinstance(v, str) else v)
    df = df.replace({"": np.nan, "NA": np.nan, "N/A": np.nan, "null": np.nan, "None": np.nan})
    rep["quality_score_before"] = quality_score(df, spec)
    rep["missing_by_column"] = {c: int(v) for c, v in df.isna().sum().items() if v}
    # types
    for c in spec.get("numeric_cols", []):
        if c in df:
            before = df[c].notna().sum(); df[c] = pd.to_numeric(df[c], errors="coerce"); note("non_numeric_values", before - df[c].notna().sum(), f"coerced non-numeric values in {c} to missing")
    for c in spec.get("date_cols", []):
        if c in df:
            before = df[c].notna().sum(); df[c] = pd.to_datetime(df[c], errors="coerce"); note("invalid_dates", before - df[c].notna().sum(), f"invalid dates in {c} set to missing")
    # duplicates
    n0 = len(df); df = df.drop_duplicates(); note("exact_duplicate_rows", n0 - len(df), "removed exact duplicate rows")
    pk = spec["pk"]
    if pk in df: n0 = len(df); df = df.dropna(subset=[pk]).drop_duplicates(subset=[pk]); note("duplicate_or_missing_keys", n0 - len(df), f"removed rows with duplicate/missing {pk}")
    # categorical consistency
    for c in spec.get("cat_cols", []):
        if c in df:
            before = df[c].copy(); df[c] = df[c].map(lambda v: " ".join(v.split()).title() if isinstance(v, str) else v)
            note("inconsistent_labels", (before.notna() & (before != df[c])).sum(), f"standardised label formatting in {c}")
    for c, allowed in spec.get("allowed", {}).items():
        if c in df:
            lookup = {a.lower(): a for a in allowed}; df[c] = df[c].map(lambda v: lookup.get(str(v).lower(), v) if pd.notna(v) else v)
            bad = df[c].notna() & ~df[c].isin(allowed); n0 = len(df); df = df[~bad]; note("invalid_category_values", n0 - len(df), f"dropped rows with unrecognised {c}")
    # impossible values → missing, then imputed
    for c in spec.get("positive_cols", []):
        if c in df: bad = df[c] <= 0; note("non_positive_values", bad.sum(), f"{c} ≤ 0 treated as missing"); df.loc[bad, c] = np.nan
    for c in spec.get("nonneg_cols", []):
        if c in df: bad = df[c] < 0; note("negative_values", bad.sum(), f"negative {c} treated as missing"); df.loc[bad, c] = np.nan
    for c, (lo, hi) in spec.get("ranges", {}).items():
        if c in df: bad = df[c].notna() & ~df[c].between(lo, hi); note("out_of_range_values", bad.sum(), f"{c} outside [{lo}, {hi}] treated as missing"); df.loc[bad, c] = np.nan
    if table == "products" and {"unit_cost", "unit_price"} <= set(df.columns):
        bad = df.unit_cost > df.unit_price; note("cost_above_price", bad.sum(), "unit_cost > unit_price treated as missing"); df.loc[bad, "unit_cost"] = np.nan
    for c in spec.get("no_future", []):
        if c in df: bad = df[c] > pd.Timestamp.today().normalize(); n0 = len(df); df = df[~bad]; note("future_dates", n0 - len(df), f"dropped rows with future {c}")
    if table == "products" and {"unit_cost", "unit_price"} <= set(df.columns):      # price-aware imputation keeps cost < price
        ratio = (df.unit_cost / df.unit_price).median()
        if pd.notna(ratio):
            m = df.unit_cost.isna() & df.unit_price.notna(); df.loc[m, "unit_cost"] = (df.unit_price[m] * ratio).round(2); note("imputed_numeric", m.sum(), f"unit_cost estimated from price × median cost ratio ({ratio:.2f})")
            m = df.unit_price.isna() & df.unit_cost.notna(); df.loc[m, "unit_price"] = (df.unit_cost[m] / ratio).round(2); note("imputed_numeric", m.sum(), "unit_price estimated from cost ÷ median cost ratio")
    # missing values
    req_date = [c for c in spec.get("date_cols", []) if c in spec["required"] and c in df]
    if req_date: n0 = len(df); df = df.dropna(subset=req_date); note("missing_required_dates", n0 - len(df), "dropped rows missing a required date")
    miss_req = [c for c in spec["required"] if c in df and df[c].isna().any()]
    if strict and miss_req:
        n0 = len(df); df = df.dropna(subset=miss_req); note("missing_required_values", n0 - len(df), "strict mode: dropped rows missing required values")
    for c in df.columns:
        n = int(df[c].isna().sum())
        if not n or c in spec.get("nullable", []): continue
        if pd.api.types.is_numeric_dtype(df[c]):
            if "category" in df and c in ("unit_price", "unit_cost"): df[c] = df[c].fillna(df.groupby("category")[c].transform("median"))
            df[c] = df[c].fillna(df[c].median()); note("imputed_numeric", n, f"filled {n} missing {c} with median")
        elif pd.api.types.is_datetime64_any_dtype(df[c]): continue
        else: df[c] = df[c].fillna("Unknown"); note("imputed_categorical", n, f"filled {n} missing {c} with 'Unknown'")
    for c in spec.get("numeric_cols", []):
        if c in df and c.endswith("_id") and df[c].notna().all() and (df[c] % 1 == 0).all(): df[c] = df[c].astype("int64") if c != "campaign_id" else df[c]
    rep.update(rows_out=len(df), rows_removed=rep["rows_in"] - len(df), quality_score_after=quality_score(df, spec))
    return df.reset_index(drop=True), rep

def clean_all(tables: dict[str, pd.DataFrame], strict: bool = False) -> tuple[dict, dict]:
    cleaned, reports = {}, {}
    for t, df in tables.items(): cleaned[t], reports[t] = clean_table(df, t, strict)
    return cleaned, reports

def validate_cleaned(cleaned: dict) -> list[str]:
    probs = []
    for t, df in cleaned.items():
        spec = TABLE_SPECS[t]
        if df[spec["pk"]].duplicated().any(): probs.append(f"{t}: duplicate primary keys remain")
        for c in spec["required"]:
            if c in df and df[c].isna().any(): probs.append(f"{t}.{c}: missing values remain")
    return probs

def cleaning_agent(state: dict) -> dict:
    strict = state.get("retry_counts", {}).get("clean", 0) > 0
    cleaned, rep = clean_all(state["raw_tables"], strict)
    probs = validate_cleaned(cleaned)
    if probs: raise ValueError("; ".join(probs))
    from utils.data_access import parse_dates
    cleaned = parse_dates(cleaned)
    tot = sum(r["rows_in"] for r in rep.values()); out = sum(r["rows_out"] for r in rep.values())
    return {"tables": cleaned, "quality_report": dict(tables=rep, summary=dict(rows_in=tot, rows_out=out, rows_removed=tot - out, issues_found=sum(sum(r["issues"].values()) for r in rep.values())))}
