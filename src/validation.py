"""Row-level validation for incoming ADP data."""

from __future__ import annotations

import pandas as pd

REQUIRED_COLUMNS = ("id", "date", "category", "amount")


def validate_dataframe(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a DataFrame into clean candidates and rejected rows.

    Every rejected row receives an ``error_reason`` column containing one or more
    semicolon-separated reasons. Missing required columns are applied to every row.
    """
    frame = data.copy()
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]

    if missing_columns:
        prefix = ", ".join(missing_columns)
        frame["error_reason"] = f"missing required column(s): {prefix}"
        return frame.iloc[0:0].copy(), frame

    frame["error_reason"] = ""

    for column in REQUIRED_COLUMNS:
        missing = frame[column].isna() | frame[column].astype(str).str.strip().eq("")
        frame.loc[missing, "error_reason"] = frame.loc[missing, "error_reason"].apply(
            lambda existing: add_reason(existing, f"missing value: {column}")
        )

    parsed_dates = pd.to_datetime(frame["date"], errors="coerce")
    invalid_dates = frame["date"].notna() & frame["date"].astype(str).str.strip().ne("") & parsed_dates.isna()
    frame.loc[invalid_dates, "error_reason"] = frame.loc[invalid_dates, "error_reason"].apply(
        lambda existing: add_reason(existing, "invalid date")
    )

    numeric_amount = pd.to_numeric(frame["amount"], errors="coerce")
    invalid_amount = frame["amount"].notna() & frame["amount"].astype(str).str.strip().ne("") & numeric_amount.isna()
    frame.loc[invalid_amount, "error_reason"] = frame.loc[invalid_amount, "error_reason"].apply(
        lambda existing: add_reason(existing, "invalid amount")
    )

    id_values = frame["id"].astype("string").str.strip()
    duplicate_ids = id_values.notna() & id_values.str.len().gt(0) & id_values.duplicated(keep="first")
    frame.loc[duplicate_ids, "error_reason"] = frame.loc[duplicate_ids, "error_reason"].apply(
        lambda existing: add_reason(existing, "duplicate id")
    )

    frame["error_reason"] = frame["error_reason"].str.strip("; ")
    rejected = frame.loc[frame["error_reason"].ne("")].copy()
    clean = frame.loc[frame["error_reason"].eq("")].drop(columns=["error_reason"]).copy()
    return clean, rejected


def add_reason(existing: str, reason: str) -> str:
    """Append a unique validation reason."""
    reasons = [item for item in existing.split(";") if item]
    if reason not in reasons:
        reasons.append(reason)
    return "; ".join(reasons)
