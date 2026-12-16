"""Agent 1 – Data Collection. Accepts CSV / Excel uploads, a CSV directory, or a database; validates formats; profiles structure."""
from __future__ import annotations
import io
from pathlib import Path
import pandas as pd
from utils.schema import TABLE_SPECS, canonical_table, LOAD_ORDER
from utils.logger import get_logger
log = get_logger("collection")
ALLOWED_EXT = {".csv", ".xlsx", ".xls"}
MAX_BYTES = 100 * 1024 * 1024

def read_file(name: str, content: bytes | Path) -> dict[str, pd.DataFrame]:
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT: raise ValueError(f"Unsupported file type '{ext}' for {name}. Use CSV or Excel.")
    raw = content.read_bytes() if isinstance(content, Path) else content
    if len(raw) > MAX_BYTES: raise ValueError(f"{name} exceeds the {MAX_BYTES//2**20} MB limit.")
    if ext == ".csv":
        t = canonical_table(name)
        if not t: raise ValueError(f"Cannot map '{name}' to a known table ({', '.join(TABLE_SPECS)}).")
        return {t: pd.read_csv(io.BytesIO(raw))}
    sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None); out = {}
    for sh, df in sheets.items():
        t = canonical_table(sh) or (canonical_table(name) if len(sheets) == 1 else None)
        if t: out[t] = df
        else: log.warning("Sheet '%s' ignored (not a known table)", sh)
    if not out: raise ValueError(f"No sheet in {name} matches a known table name.")
    return out

def profile(tables: dict[str, pd.DataFrame]) -> dict:
    rep = {}
    for t, df in tables.items():
        spec = TABLE_SPECS[t]; missing = [c for c in spec["required"] if c not in df.columns]
        rep[t] = dict(rows=len(df), columns={c: str(df[c].dtype) for c in df.columns}, missing_required_columns=missing, unexpected_columns=[c for c in df.columns if c not in {*spec['required'], *spec.get('numeric_cols', []), *spec.get('date_cols', []), *spec.get('cat_cols', [])}][:10], valid=not missing and len(df) > 0)
    return rep

def can_analyse(tables) -> bool:
    ok = lambda t: t in tables and not profile({t: tables[t]})[t]["missing_required_columns"]
    return ok("sales") or all(ok(t) for t in ("orders", "order_items", "products"))

def collect(state: dict) -> dict:
    src = state.get("source") or {"type": "csv_dir"}; tables: dict[str, pd.DataFrame] = {}
    if src["type"] == "files":
        for name, content in src["files"].items(): tables.update(read_file(name, content))
    elif src["type"] == "csv_dir":
        from utils.config import DATA_DIR
        d = Path(src.get("path") or DATA_DIR)
        for f in sorted(d.glob("*.csv")):
            t = canonical_table(f.name)
            if t: tables[t] = pd.read_csv(f)
    elif src["type"] == "database":
        from utils.data_access import load_tables
        tables = dict(load_tables("database", src.get("url"), use_cache=False))
    elif src["type"] == "tables":
        tables = dict(src["tables"])
    else: raise ValueError(f"Unknown source type {src['type']}")
    if not tables: raise ValueError("No recognised datasets were found in the source.")
    rep = profile(tables); ok = can_analyse(tables)
    return {"raw_tables": tables, "schema_report": rep, "source_valid": ok, "errors": [] if ok else ["Dataset cannot be analysed: need `sales`, or `orders` + `order_items` + `products` with required columns."]}
