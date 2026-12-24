# Testing
Automated offline:
- pip install -r requirements-dev.txt
- Set QT_QPA_PLATFORM=offscreen
- python -m unittest discover tests

The suite injects an isolated mongomock database and uses synthetic data and a stand-in Gemini
server. It does not verify real replica-set transactions, permissions granted in Atlas, or networking.

## Live Atlas validation (separate test database)
1. Configure a valid private MONGODB_URI and MONGODB_DATABASE pointing to a new test database.
2. Run python -m scripts.init_db and verify Database ready: 14 collections.
3. Configure a restricted runtime database user and run python -m scripts.create_user.
4. Sign in, create a synthetic case, inventory sample data, confirm and parse CSV records,
   run analyses, generate a report and check the audit trail. Check cross-officer access.
5. Verify from a runtime-account MongoDB shell that audit updates/deletions are denied,
   and deliberately abort a test transaction to verify rollback. Do not use production case data.

## Manual checks on Windows (not yet done)
1. Build with build_windows.ps1; run setup, then the app.
2. Every screen renders; Tamil is readable on screen and in PDF and DOCX.
3. Auto-lock and logout clear case data.
4. With Gemini and synthetic data: ask in English and Tamil and check each citation.
5. An officer cannot see another officer's case through the app.
6. Disconnect the network: database-dependent operations should show a safe error.

## Known limits
No independent security review. Atlas connectivity is required; the app directly uses a database
credential, so service-level case isolation does not protect against direct database access.
A database administrator can alter audit records. Atlas transaction time/resource constraints may
limit large imports; concurrent writes may need retrying. Large scans block the window.
The PostgreSQL migration helper is tested with synthetic rows, not a live legacy database.
