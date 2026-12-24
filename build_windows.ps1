$ErrorActionPreference = "Stop"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
.\.venv\Scripts\pyinstaller.exe --noconfirm --windowed --name AICW --collect-data docx main.py
if ($LASTEXITCODE) { throw "App build failed" }
.\.venv\Scripts\pyinstaller.exe --noconfirm --console --name AICW-setup --paths . scripts\setup.py
if ($LASTEXITCODE) { throw "Setup build failed" }
