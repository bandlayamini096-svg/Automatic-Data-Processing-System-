"""Transformation and summary metric helpers."""

from __future__ import annotations

from typing import Any

import pandas as pd


def transform_dataframe(data: pd.DataFrame) -> pd.DataFrame:
    """Normalise text, dates, amounts, and remove duplicate IDs."""
    frame = data.copy()

    frame["id"] = frame["id"].astype("string").str.strip().str.upper()
    frame["category"] = frame["category"].astype("string").str.strip().str.title()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    frame["amount"] = pd.to_numeric(frame["amount"], errors="coerce").astype(float)

    frame = frame.drop_duplicates(subset=["id"], keep="first")
    frame = frame.reset_index(drop=True)
    return frame


def calculate_metrics(clean: pd.DataFrame) -> dict[str, Any]:
    """Calculate overall and category-wise summary metrics."""
    category_totals: dict[str, float] = {}
    if not clean.empty:
        totals = clean.groupby("category", sort=True)["amount"].sum()
        category_totals = {str(category): float(value) for category, value in totals.items()}

    return {
        "total_amount": float(clean["amount"].sum()) if not clean.empty else 0.0,
        "clean_rows": len(clean),
        "category_totals": category_totals,
    }
