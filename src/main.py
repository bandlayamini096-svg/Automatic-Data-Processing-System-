"""Command-line entry point for the Automatic Data Processing system."""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from .ingestion import (
    discover_files,
    ensure_directories,
    file_hash,
    iter_supported_files,
    read_input_file,
)
from .storage import (
    create_audit_row,
    export_clean_csv,
    export_markdown_report,
    export_rejected_csv,
    finish_audit_row,
    initialize_database,
    is_hash_processed,
    save_clean_records,
)
from .transformation import calculate_metrics, transform_dataframe
from .validation import validate_dataframe

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
INCOMING = ROOT / "incoming"
PROCESSED = ROOT / "processed"
REJECTED = ROOT / "rejected"
REPORTS = ROOT / "reports"
DATABASE = ROOT / "data" / "adp.db"


def setup() -> None:
    """Create project folders and database tables."""
    ensure_directories(INCOMING, PROCESSED, REJECTED, REPORTS, DATABASE.parent)
    initialize_database(DATABASE)


def process_file(path: Path) -> bool:
    """Process one input file and log the complete run."""
    setup()
    digest = file_hash(path)
    if is_hash_processed(DATABASE, digest):
        LOGGER.info("Skipping already processed file: %s", path.name)
        return False

    try:
        data = read_input_file(path)
    except Exception as exc:
        run_id, _ = create_audit_row(DATABASE, path.name, digest, 0)
        finish_audit_row(DATABASE, run_id, 0, 0, "failed")
        LOGGER.exception("Failed to read %s: %s", path.name, exc)
        return False

    run_id, _ = create_audit_row(DATABASE, path.name, digest, len(data))
    try:
        clean_candidates, rejected = validate_dataframe(data)
        clean = transform_dataframe(clean_candidates)

        save_clean_records(DATABASE, clean, path.name)
        clean_path = export_clean_csv(clean, PROCESSED, path.name)
        rejected_path = export_rejected_csv(rejected, REJECTED, path.name)
        metrics = calculate_metrics(clean)
        report_path = export_markdown_report(
            REPORTS,
            path.name,
            len(data),
            len(clean),
            len(rejected),
            metrics,
        )
        finish_audit_row(DATABASE, run_id, len(clean), len(rejected), "success")

        LOGGER.info(
            "Processed %s: total=%d clean=%d rejected=%d",
            path.name,
            len(data),
            len(clean),
            len(rejected),
        )
        LOGGER.info("Clean output: %s", clean_path)
        LOGGER.info("Report: %s", report_path)
        if rejected_path:
            LOGGER.info("Rejected output: %s", rejected_path)
        return True
    except Exception as exc:
        finish_audit_row(DATABASE, run_id, 0, len(data), "failed")
        LOGGER.exception("Failed while processing %s: %s", path.name, exc)
        return False


def run_once(source: Path | None = None) -> None:
    """Process all supported files once."""
    setup()
    if source is None:
        files = discover_files(INCOMING)
    elif source.is_dir():
        files = discover_files(source)
    else:
        files = list(iter_supported_files([source]))

    for path in files:
        process_file(path)


def run_watcher() -> None:
    """Watch the incoming folder and process new supported files."""
    try:
        from watchdog.events import FileSystemEvent, FileSystemEventHandler
        from watchdog.observers import Observer
    except ImportError:
        LOGGER.error("watchdog is not installed; install requirements.txt first")
        return

    class InputHandler(FileSystemEventHandler):
        """Process completed file creation and move events."""

        def on_created(self, event: FileSystemEvent) -> None:
            self._handle(event)

        def on_moved(self, event: FileSystemEvent) -> None:
            self._handle(event)

        def _handle(self, event: FileSystemEvent) -> None:
            path = Path(event.src_path)
            if hasattr(event, "dest_path"):
                path = Path(event.dest_path)
            if path.is_file() and path.suffix.lower() in {".csv", ".json"}:
                time.sleep(0.2)
                process_file(path)

    setup()
    run_once()
    observer = Observer()
    observer.schedule(InputHandler(), str(INCOMING), recursive=False)
    observer.start()
    LOGGER.info("Watching %s. Press Ctrl+C to stop.", INCOMING)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        LOGGER.info("Stopping folder watcher")
        observer.stop()
    observer.join()


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(description="Automatic Data Processing System")
    parser.add_argument("--watch", action="store_true", help="watch incoming/ continuously")
    parser.add_argument("--source", type=Path, default=None,
                        help="optional source file or directory")
    return parser


def main() -> None:
    """Configure logging and run the requested mode."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args()
    if args.watch:
        run_watcher()
    else:
        run_once(args.source)


if __name__ == "__main__":
    main()
