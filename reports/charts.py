"""Matplotlib charts rendered to PNG bytes for embedding in PDFs."""
from __future__ import annotations
import io
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

NAVY, TEAL, ORANGE, GREY, RED = "#1F3A5F", "#2A9D8F", "#E9A23B", "#8D99AE", "#C8553D"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25})

def _png(fig) -> io.BytesIO:
    buf = io.BytesIO(); fig.tight_layout(); fig.savefig(buf, format="png", dpi=170); plt.close(fig); buf.seek(0); return buf

def line(x, series: dict[str, list], title: str, money=True, w=6.6, h=2.6):
    fig, ax = plt.subplots(figsize=(w, h))
    for (n, y), c in zip(series.items(), [NAVY, TEAL, ORANGE, RED]): ax.plot(x, y, label=n, color=c, lw=1.8)
    ax.set_title(title, loc="left", fontweight="bold")
    if money: ax.yaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    if len(series) > 1: ax.legend(frameon=False)
    step = max(1, len(x) // 12); ax.set_xticks(list(x)[::step]); plt.setp(ax.get_xticklabels(), rotation=45, ha="right"); return _png(fig)

def bars(labels, values, title: str, money=True, horizontal=True, w=6.6, h=2.6, color=NAVY):
    fig, ax = plt.subplots(figsize=(w, h)); labels = [str(l)[:28] for l in labels]
    (ax.barh(labels[::-1], list(values)[::-1], color=color) if horizontal else ax.bar(labels, values, color=color))
    ax.set_title(title, loc="left", fontweight="bold")
    fmt = (lambda v, _: f"${v/1000:,.0f}k") if money else (lambda v, _: f"{v:,.0f}")
    (ax.xaxis if horizontal else ax.yaxis).set_major_formatter(fmt)
    if not horizontal: plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    return _png(fig)

def forecast_chart(hist: pd.DataFrame, fc: pd.DataFrame, title="Revenue forecast"):
    fig, ax = plt.subplots(figsize=(6.6, 2.7))
    ax.plot(hist.month, hist.actual, color=NAVY, lw=1.8, label="Actual"); ax.plot(fc.month, fc.forecast, color=ORANGE, lw=2, marker="o", label="Forecast")
    ax.fill_between(fc.month, fc.lower, fc.upper, color=ORANGE, alpha=.2, label="≈80% interval")
    ax.yaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k"); ax.set_title(title, loc="left", fontweight="bold"); ax.legend(frameon=False); return _png(fig)
