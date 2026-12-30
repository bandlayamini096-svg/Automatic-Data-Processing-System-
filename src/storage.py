"""SQLite storage and output export helpers."""

from __future__ import annotations

import sqlite3
from contextlib import closing
import uuid
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd


def ensure_directories(*paths: Path) -> None:
    """Create all requested directories."""
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def initialize_database(database_path: Path) -> None:
    """Create the database and required tables."""
    ensure_directories(database_path.parent)
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY,
                date TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                source_file TEXT,
                processed_at TEXT
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS run_audit (
                run_id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                total_rows INTEGER NOT NULL,
                clean_rows INTEGER NOT NULL,
                rejected_rows INTEGER NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        connection.commit()


def is_hash_processed(database_path: Path, file_hash: str) -> bool:
    """Return whether a successful audit row exists for a file hash."""
    with closing(sqlite3.connect(database_path)) as connection:
        row = connection.execute(
            "SELECT 1 FROM run_audit WHERE file_hash = ? AND status = 'success' LIMIT 1",
            (file_hash,),
        ).fetchone()
    return row is not None


def create_audit_row(database_path: Path, file_name: str, file_hash: str,
                     total_rows: int) -> tuple[str, str]:
    """Insert a running audit row and return its run ID and start timestamp."""
    run_id = str(uuid.uuid4())
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            """
            INSERT INTO run_audit
            (run_id, file_name, file_hash, started_at, finished_at,
             total_rows, clean_rows, rejected_rows, status)
            VALUES (?, ?, ?, ?, NULL, ?, 0, 0, 'running')
            """,
            (run_id, file_name, file_hash, started_at, total_rows),
        )
    return run_id, started_at


def finish_audit_row(database_path: Path, run_id: str, clean_rows: int,
                     rejected_rows: int, status: str) -> None:
    """Mark an audit row as finished."""
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            """
            UPDATE run_audit
            SET finished_at = ?, clean_rows = ?, rejected_rows = ?, status = ?
            WHERE run_id = ?
            """,
            (finished_at, clean_rows, rejected_rows, status, run_id),
        )


def save_clean_records(database_path: Path, clean: pd.DataFrame,
                       source_file: str) -> None:
    """Upsert clean records into SQLite."""
    if clean.empty:
        return
    records = clean.copy()
    records["source_file"] = source_file
    records["processed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")

    with closing(sqlite3.connect(database_path)) as connection:
        for row in records.to_dict(orient="records"):
            connection.execute(
                """
                INSERT INTO records (id, date, category, amount, source_file, processed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    date = excluded.date,
                    category = excluded.category,
                    amount = excluded.amount,
                    source_file = excluded.source_file,
                    processed_at = excluded.processed_at
                """,
                (row["id"], row["date"], row["category"], float(row["amount"]),
                 row["source_file"], row["processed_at"]),
            )


def export_clean_csv(clean: pd.DataFrame, output_directory: Path,
                     source_name: str) -> Path:
    """Export transformed records to a processed CSV file."""
    ensure_directories(output_directory)
    output_path = output_directory / f"{Path(source_name).stem}_clean.csv"
    clean.to_csv(output_path, index=False)
    return output_path


def export_rejected_csv(rejected: pd.DataFrame, output_directory: Path,
                       source_name: str) -> Path | None:
    """Export invalid rows to a rejected CSV, if any."""
    if rejected.empty:
        return None
    ensure_directories(output_directory)
    output_path = output_directory / f"{Path(source_name).stem}_rejected.csv"
    rejected.to_csv(output_path, index=False)
    return output_path


def export_markdown_report(report_directory: Path, file_name: str,
                           total_rows: int, clean_rows: int,
                           rejected_rows: int, metrics: dict[str, object]) -> Path:
    """Write a daily Markdown summary report."""
    ensure_directories(report_directory)
    today = datetime.now().strftime("%Y-%m-%d")
    report_path = report_directory / f"{today}_summary.md"

    lines = [
        f"# ADP Daily Summary - {today}",
        "",
        f"- Source file: `{file_name}`",
        f"- Total rows: {total_rows}",
        f"- Clean rows: {clean_rows}",
        f"- Rejected rows: {rejected_rows}",
        f"- Total amount: {float(metrics['total_amount']):.2f}",
        "",
        "## Category Totals",
        "",
        "| Category | Amount |",
        "|---|---:|",
    ]
    category_totals = metrics.get("category_totals", {})
    if isinstance(category_totals, dict):
        for category, amount in sorted(category_totals.items(), key=lambda item: item[0]):
            lines.append(f"| {category} | {float(amount):.2f} |")
    if report_path.exists():
        with report_path.open("a", encoding="utf-8") as handle:
            handle.write("\n\n" + "\n".join(lines[1:]))
    else:
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path
