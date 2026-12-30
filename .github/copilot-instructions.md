# Automatic Data Processing System

- Use Python 3.10 or newer.
- Keep the four-layer modular structure under `src/`.
- Use pandas, watchdog, and SQLite without bare-print error handling.
- Preserve per-row validation and routing to `rejected/`.
- Track processed file hashes before skipping duplicate files.
- Run tests with `python -m pytest`.
