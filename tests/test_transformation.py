"""Transformation unit tests."""

import pandas as pd

from src.transformation import calculate_metrics, transform_dataframe


def test_transformation_normalises_values_and_metrics() -> None:
    data = pd.DataFrame([
        {"id": " a1 ", "date": "2026-12-30", "category": " sales ", "amount": "12.5"},
        {"id": "A2", "date": "2026-12-29", "category": "support", "amount": 7.5},
        {"id": "A1", "date": "2026-12-28", "category": "sales", "amount": 99.0},
    ])

    clean = transform_dataframe(data)
    metrics = calculate_metrics(clean)

    assert len(clean) == 2
    assert clean.iloc[0]["id"] == "A1"
    assert clean.iloc[0]["category"] == "Sales"
    assert clean.iloc[0]["date"] == "2026-12-30"
    assert clean.iloc[0]["amount"] == 12.5
    assert metrics["total_amount"] == 20.0
    assert metrics["category_totals"] == {"Sales": 12.5, "Support": 7.5}
