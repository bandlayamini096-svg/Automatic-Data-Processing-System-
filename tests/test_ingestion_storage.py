"""Ingestion and storage unit tests."""

import tempfile
from pathlib import Path

import pandas as pd

from src.ingestion import file_hash, read_input_file
from src.storage import initialize_database, is_hash_processed


def test_hash_and_csv_ingestion() -> None:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "input.csv"
        pd.DataFrame([{"id": "A1", "amount": 10}]).to_csv(path, index=False)

        frame = read_input_file(path)

        assert len(frame) == 1
        assert len(file_hash(path)) == 64


def test_database_hash_tracking() -> None:
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "adp.db"
        initialize_database(database)

        assert not is_hash_processed(database, "missing-hash")
