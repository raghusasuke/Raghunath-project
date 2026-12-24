# AI Investigation Chat & CoWork System — Stages 1-7

## Setup (Windows, PowerShell)
1. Install Python 3.12. Create a MongoDB Atlas cluster and a database user.
   Allow only your trusted client IPs in Atlas Network Access. Do not expose the cluster publicly.
2. `py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt`
3. Copy `.env.example` to `.env`, and paste your Atlas connection URI into `MONGODB_URI`.
   Alternatively put your private `atlas-credentials.env` file in the project directory.
   Existing environment variables take precedence; `.env` takes precedence over the Atlas file.
   Set `MONGODB_DATABASE` if you want a different database; default: `cybercrime_investigation`.
   Do not commit either credentials file. Rotate previously shared credentials.
4. With a setup database account, run `python -m scripts.init_db`.
   This creates 14 application collections, indexes, roles and an internal ID-counter collection.
5. Configure the restricted runtime database account (see security below), then run
   `python -m scripts.create_user` to create the first application account, then `python main.py`.
   Run from the directory containing your private environment file.
   MongoDB Atlas is a network dependency; MongoDB must support multi-document transactions (replica set).

## Existing PostgreSQL data (optional one-time migration)
The MongoDB application no longer requires PostgreSQL. Existing rows are not automatically copied.
Back up the old database, stop writes to it, and use a fresh Atlas database name. With authorization
to transfer the records to Atlas, install `pip install psycopg2-binary`, set `LEGACY_POSTGRES_URL`
to the old database URI using a read-only database user (never commit it), and run
`python -m scripts.migrate_postgres` with a MongoDB setup account. It copies the tables in a
transaction, preserves IDs and references, translates roles, and initializes ID counters. It refuses
a nonempty destination other than seeded roles. Compare the printed counts with the source and
verify sample case histories before switching. Original evidence and report files remain local;
the database contains their paths and metadata. Large migrations may need a separately planned
bulk transfer because Atlas transactions have time and resource limits. No source rows are deleted.

## Testing
Install development dependencies: `pip install -r requirements-dev.txt`. On Windows run
`$env:QT_QPA_PLATFORM="offscreen"; python -m unittest discover tests`.
These tests explicitly inject a process-local MongoDB mock with synthetic data, never Atlas credentials.
They cover schema initialization, duplicate constraints, same-case references, login, access controls,
evidence integrity, parsing, indicators, AI chat, reports, audit operations and legacy row conversion.
The mock does not implement real MongoDB transactions or network/authentication behavior.
Use a separate Atlas test database for live integration checks.

## Stages
1 structure, database, window (done) · 2 login, dashboard, cases (done) · 3 evidence, SHA-256 (done) ·
4 parsers (done) | 5 analysis (done) | 6 Gemini API chat (synthetic REST test passed; UI untested) | 7 reports (done) | 8 security testing, packaging (Windows build not yet verified)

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

## Gemini API chat (Stage 6)
Chat uses Gemini 3.5 Flash-Lite and keyword-ranked case context, not a local model.
Set GEMINI_API_KEY or create gemini-credentials.env in the project folder; see
DEMO_README.txt for setup. Keep the key out of Git. Free-tier limits apply.
Case context is sent to Google. Free-tier content may be used to improve Google
products; use synthetic data for the demo.
Automated tests use a stand-in server. A synthetic API test returned OK; the full
chat UI and answer quality, including Tamil, are untested.

## Reports (Stage 7)
Saved under `AICW_REPORT_DIR` (default `~/AICW_reports`), one new version per generation, never
overwritten. Evidence hashes are re-verified first. All outputs are drafts. PDF is produced with Qt
rather than ReportLab for correct Tamil shaping. No legal advice is generated.

## Security and packaging (Stage 8)
- Keep the MongoDB URI secret and use a separate setup account for index/collection creation.
  Use Atlas Database Access to create a custom runtime database role allowing find on application
  collections, insert/update on writable collections and the counters, but only find/insert on
  audit_logs. Do not grant delete, drop, or audit update privileges. Allow listCollections on the
  database for the health check. The runtime app also rejects audit updates at the service layer.
  Do not give the runtime credential a broader role that bypasses these restrictions.
  A database administrator can still modify logs. SQL triggers are no longer available.
- Atlas stores case descriptions, parsed data (including raw fields), chat, report metadata and
  audit records remotely. The application is a direct-to-database desktop client, not a secure
  multi-tenant server; anyone holding its runtime URI can bypass application permissions.
  Do not use real case/evidence data without organizational authorization, appropriate access
  controls, data residency review and an independent security review. Original files stay local.
- Build on Windows: ` .\build_windows.ps1`. Run `dist\AICW-setup\AICW-setup.exe` once with a setup
  database account, then `dist\AICW\AICW.exe` with restricted runtime credentials.
  Keep the credentials outside packaged binaries and run both from a directory containing the private
  environment file. See TESTING.md.
