"""Validation unit tests."""

import pandas as pd

from src.validation import validate_dataframe


def test_validation_splits_bad_rows() -> None:
    data = pd.DataFrame([
        {"id": "A1", "date": "2026-12-30", "category": "Sales", "amount": "12.5"},
        {"id": "A2", "date": "bad-date", "category": "Sales", "amount": "bad"},
        {"id": "A1", "date": "2026-12-29", "category": "Sales", "amount": "15.0"},
    ])

    clean, rejected = validate_dataframe(data)

    assert len(clean) == 1
    assert len(rejected) == 2
    assert rejected["error_reason"].str.contains("invalid date").any()
    assert rejected["error_reason"].str.contains("duplicate id").any()


def test_missing_required_columns_are_rejected() -> None:
    data = pd.DataFrame([{"id": "A1", "date": "2026-12-30"}])

    clean, rejected = validate_dataframe(data)

    assert clean.empty
    assert len(rejected) == 1
    assert "missing required column" in rejected.iloc[0]["error_reason"]
