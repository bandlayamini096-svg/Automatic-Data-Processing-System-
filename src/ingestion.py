"""File ingestion and SHA-256 hash tracking."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Iterable

import pandas as pd

LOGGER = logging.getLogger(__name__)
SUPPORTED_SUFFIXES = {".csv", ".json"}


def ensure_directories(*paths: Path) -> None:
    """Create project directories if they do not exist."""
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def file_hash(path: Path) -> str:
    """Calculate a SHA-256 hash for a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_files(directory: Path) -> list[Path]:
    """Find supported CSV and JSON files in a directory."""
    ensure_directories(directory)
    return sorted(
        (path for path in directory.iterdir()
         if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES),
        key=lambda item: item.name.lower(),
    )


def read_input_file(path: Path) -> pd.DataFrame:
    """Read one CSV or JSON file into a pandas DataFrame."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix == ".json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported input file type: {suffix}")


def iter_supported_files(paths: Iterable[Path]) -> Iterable[Path]:
    """Yield supported files from an iterable of paths."""
    for path in paths:
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            yield path
