python -c "import sqlite3; c=sqlite3.connect('data/adp.db'); print(c.execute('SELECT * FROM records').fetchall()); print(c.execute('SELECT * FROM run_audit').fetchall())"# Automatic Data Processing (ADP) System

A modular Python pipeline that ingests CSV and JSON files, validates and transforms rows, saves clean records to SQLite, routes rejected rows to CSV, and writes daily Markdown summaries.

## Project structure

```text
incoming/       Drop zone for CSV and JSON files
processed/      Cleaned CSV exports
rejected/       Invalid rows with error_reason
reports/        Daily Markdown summaries
data/adp.db     SQLite database
src/            ingestion, validation, transformation, storage, and CLI modules
sample_data/    Sample messy CSV for testing
tests/          Pytest unit tests
```

## Setup

Open a terminal in the project root.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again.

## Run the sample pipeline

The sample can be processed directly:

```powershell
python -m src.main --source sample_data\messy_sales.csv
```

Alternatively, copy it to the drop zone and run the normal one-time pipeline:

```powershell
Copy-Item sample_data\messy_sales.csv incoming\messy_sales.csv
python -m src.main
```

The pipeline creates:

- `processed/messy_sales_clean.csv`
- `rejected/messy_sales_rejected.csv` when invalid rows exist
- `reports/YYYY-MM-DD_summary.md`
- `data/adp.db` with `records` and `run_audit` tables

Already processed files are skipped using a SHA-256 hash recorded in `run_audit`.

## Watch mode

```powershell
python -m src.main --watch
```

Place a CSV or JSON file in `incoming/` while the watcher runs. Stop with `Ctrl+C`.

## Run tests

```powershell
python -m pytest -q
```

## Database inspection

```powershell
python -c "import sqlite3; c=sqlite3.connect('data/adp.db'); print(c.execute('SELECT * FROM records').fetchall()); print(c.execute('SELECT * FROM run_audit').fetchall())"
```
