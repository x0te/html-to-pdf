@echo off
cd /d "%~dp0"
echo Starting HTML to PDF converter at http://localhost:8765
start "" http://localhost:8765
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8765 --host 127.0.0.1
