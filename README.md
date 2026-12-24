# AI Investigation Chat & CoWork System — Stages 1-7

## Setup (Windows, PowerShell)
1. Install Python 3.12 and PostgreSQL.
2. `createdb -U postgres aicw` (or create `aicw` in pgAdmin).
3. `py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt`
4. `$env:AICW_DATABASE_URL="postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/aicw"`
5. `python -m scripts.init_db` then `python -m scripts.create_user`, then `python main.py`

## Testing
Use a separate, empty test database (tests create the schema in it):
set `AICW_DATABASE_URL` to it, then `python -m unittest discover tests`.

Tests cover: 14 tables, repeatable setup, append-only audit log, case isolation,
login, officer case isolation, case validation, the case screen and auto-lock. Tested on Linux, not yet on Windows.

## Stages
1 structure, database, window (done) · 2 login, dashboard, cases (done) · 3 evidence, SHA-256 (done) ·
4 parsers (done) · 5 analysis (done) · 6 local AI chat (done, not yet run with a real model) · 7 reports (done) · 8 security testing, packaging (Windows build not yet verified)

## Access rules
Officers see only the cases they created; Administrators see all. Auto-lock defaults to 5 minutes
(`AICW_LOCK_MINUTES`) and discards unsaved form input. User creation is by local script.
Five failed logins block that account for 15 minutes.

## Evidence (Stage 3)
Scan the linked folder, verify SHA-256 hashes, then confirm files for parsing. Originals are opened
read-only; the first recorded hash is never replaced. Symbolic links are skipped. Large folders block
the window while hashing. `sample_data/` holds invented records for demonstration.

## Parsing (Stage 4)
Confirm a file in Evidence Manager, then choose its record type in File Analysis. CSV, XLSX and XLS
only (PDF and TXT are inventoried but not parsed), 50 MB maximum. Dates: DD-MM-YYYY or YYYY-MM-DD,
times as recorded in the source (no time zone conversion). Store long numbers as text in Excel.
Column names accepted are listed in `app/parsers/fields.py`. Rejected rows are shown once, not saved.

## Analysis (Stage 5)
Contacts, daily and hourly activity, monthly debits/credits and cross-record matches, each with source
file and row. A spike is a day with 5+ records above mean + 2 standard deviations (7+ day span).

## Local AI chat (Stage 6)
Install Ollama, then `ollama pull gemma3:4b` and `ollama pull bge-m3`. Start Ollama and the app.
Change models with `AICW_CHAT_MODEL` / `AICW_EMBED_MODEL`. Only loopback addresses and non-cloud
models are accepted. Each answer uses case details, computed summaries (top 10 rows) and up to 25
records, so it may not cover every record. Embeddings are cached in memory only. Automated tests use
a stand-in server: real answer quality, Tamil included, is untested.

## Reports (Stage 7)
Saved under `AICW_REPORT_DIR` (default `~/AICW_reports`), one new version per generation, never
overwritten. Evidence hashes are re-verified first. All outputs are drafts. PDF is produced with Qt
rather than ReportLab for correct Tamil shaping. No legal advice is generated.

## Security and packaging (Stage 8)
- After `init_db`, run `psql -U postgres -d aicw -f scripts/app_role.sql`, set a password with
  `\password aicw_app`, and run the app as `aicw_app`, which cannot alter audit records.
- Build on Windows: `.\build_windows.ps1`. Run `dist\AICW-setup\AICW-setup.exe` once (as the database
  owner), then `dist\AICW\AICW.exe`. See TESTING.md.
