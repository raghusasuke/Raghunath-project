Persistent demo (synthetic data only)

From this folder in PowerShell, run:
.\.demo-venv\Scripts\python.exe demo.py

Sign in as demo with the password created during setup.

This demo uses the configured MongoDB Atlas database.
The synthetic case PERSIST-TEST-001 survived an app restart.
The earlier in-memory demo data was not migrated.
Evidence, parsing, and AI chat were not tested in this check.

Keep atlas-credentials.env private and out of version control.

On another Windows machine with Python 3.11, from the project folder:
py -3.11 -m venv .demo-venv
.\.demo-venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Configure MongoDB separately; do not upload .demo-venv or credentials.

Gemini chat uses the gemini-3.5-flash-lite API.
Obtain a free-tier key in Google AI Studio. On the machine running the app,
set GEMINI_API_KEY, or create gemini-credentials.env in this folder containing:
GEMINI_API_KEY=your_key_here
Keep the key file private and out of version control. Free-tier limits apply.
Free-tier content may be used to improve Google products; use synthetic data.
A synthetic API test returned OK; the full chat UI has not yet been tested.