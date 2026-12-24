# Testing
Automated: set `AICW_DATABASE_URL` to an empty test database, then `python -m unittest discover tests`.
They use synthetic data and a stand-in AI server, on Linux with an off-screen display.

## Manual checks on Windows (not yet done)
1. Build with `build_windows.ps1`; run setup, then the app.
2. Every screen renders; Tamil is readable on screen and in PDF and DOCX.
3. Auto-lock and logout clear case data.
4. With real Ollama models: ask in English and Tamil and check each citation.
5. An officer cannot see another officer's case.
6. Disconnect the network: all features still work.

## Known limits
No independent security review. Database and reports are not encrypted by the app (use BitLocker).
A database superuser can alter audit records. Large scans block the window.
