"""Streamlit web interface for the Automatic Data Processing system."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from src.ingestion import file_hash
from src.main import DATABASE, INCOMING, PROCESSED, REJECTED, process_file, setup
from src.storage import is_hash_processed

ROOT = Path(__file__).resolve().parent


def read_table(table_name: str) -> pd.DataFrame:
    """Read a SQLite table into a pandas DataFrame."""
    allowed = {"records", "run_audit"}
    if table_name not in allowed:
        raise ValueError("Unsupported table")

    setup()
    with sqlite3.connect(DATABASE) as connection:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", connection)


def latest_rejected_rows() -> tuple[Path | None, pd.DataFrame]:
    """Return the newest rejected CSV and its contents."""
    files = sorted(REJECTED.glob("*_rejected.csv"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not files:
        return None, pd.DataFrame()

    latest = files[0]
    try:
        return latest, pd.read_csv(latest)
    except Exception:
        return latest, pd.DataFrame()


def latest_processed_csv() -> Path | None:
    """Return the newest cleaned CSV in the processed folder."""
    files = sorted(PROCESSED.glob("*_clean.csv"), key=lambda path: path.stat().st_mtime, reverse=True)
    return files[0] if files else None


def latest_audit_for_hash(file_digest: str) -> pd.DataFrame:
    """Fetch the latest audit rows for a SHA-256 digest."""
    with sqlite3.connect(DATABASE) as connection:
        return pd.read_sql_query(
            """
            SELECT * FROM run_audit
            WHERE file_hash = ?
            ORDER BY started_at DESC
            LIMIT 1
            """,
            connection,
            params=(file_digest,),
        )


st.set_page_config(page_title="ADP System", page_icon="📊", layout="wide")
st.title("📊 Automatic Data Processing System")
st.caption("Upload data, run the existing ADP pipeline, and inspect results.")

setup()

uploaded = st.file_uploader("Upload CSV or JSON", type=["csv", "json"])

if uploaded is not None:
    safe_name = Path(uploaded.name).name
    destination = INCOMING / safe_name

    if st.button("Process uploaded file", type="primary"):
        destination.write_bytes(uploaded.getvalue())
        digest = file_hash(destination)
        skipped = is_hash_processed(DATABASE, digest)

        if skipped:
            st.warning("Duplicate file detected by SHA-256. This file was skipped.")
        else:
            with st.spinner("Running validation and transformation..."):
                succeeded = process_file(destination)

            if succeeded:
                st.success("Pipeline completed successfully.")
            else:
                st.error("The pipeline could not complete this file. Check the audit log for details.")

        audit = latest_audit_for_hash(digest)
        if not audit.empty:
            row = audit.iloc[0]
            status = str(row["status"])

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total rows", int(row["total_rows"]))
            col2.metric("Clean rows", int(row["clean_rows"]))
            col3.metric("Rejected rows", int(row["rejected_rows"]))
            col4.metric("Status", status.title())

            with st.expander("Run details"):
                st.write(
                    {
                        "file_name": row["file_name"],
                        "file_hash": row["file_hash"],
                        "run_id": row["run_id"],
                        "started_at": row["started_at"],
                        "finished_at": row["finished_at"],
                    }
                )
        else:
            st.info("No audit row was found for this file.")

st.divider()

records = read_table("records")
audit = read_table("run_audit")

tab_records, tab_audit, tab_rejected, tab_download = st.tabs(
    ["Clean Records", "Audit Log", "Rejected Rows", "Download"]
)

with tab_records:
    st.subheader("Clean records")
    if records.empty:
        st.info("No clean records are stored yet.")
    else:
        st.dataframe(records.sort_values("processed_at", ascending=False), use_container_width=True)

with tab_audit:
    st.subheader("Run audit log")
    if audit.empty:
        st.info("No pipeline runs have been logged yet.")
    else:
        st.dataframe(audit.sort_values("started_at", ascending=False), use_container_width=True)

with tab_rejected:
    st.subheader("Latest quarantined/rejected rows")
    rejected_path, rejected = latest_rejected_rows()
    if rejected_path is None:
        st.info("No rejected CSV files are available yet.")
    else:
        st.caption(f"Latest file: `{rejected_path.name}`")
        if rejected.empty:
            st.info("The latest rejected file contains no readable rows.")
        else:
            st.dataframe(rejected, use_container_width=True)

with tab_download:
    st.subheader("Latest processed CSV")
    processed_path = latest_processed_csv()
    if processed_path is None:
        st.info("No processed CSV is available yet.")
    else:
        st.caption(f"Latest file: `{processed_path.name}`")
        st.download_button(
            "Download processed CSV",
            data=processed_path.read_bytes(),
            file_name=processed_path.name,
            mime="text/csv",
        )
