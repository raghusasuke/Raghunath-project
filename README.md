# AI Investigation Chat & CoWork System — Stage 1

## Setup (Windows, PowerShell)
1. Install Python 3.12 and PostgreSQL.
2. `createdb -U postgres aicw` (or create `aicw` in pgAdmin).
3. `py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt`
4. `$env:AICW_DATABASE_URL="postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/aicw"`
5. `python -m scripts.init_db` then `python main.py`

## Testing
Use a separate, empty test database (tests create the schema in it):
set `AICW_DATABASE_URL` to it, then `python -m unittest discover tests`.

Tests cover: 14 tables, repeatable setup, append-only audit log, case isolation,
the database button and disabled navigation. Tested on Linux, not yet on Windows.

## Stages
1 structure, database, window (done) · 2 login, dashboard, cases · 3 evidence, SHA-256 ·
4 parsers · 5 analysis · 6 local AI chat · 7 reports · 8 security testing, packaging
