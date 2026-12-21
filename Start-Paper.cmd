@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-web.txt
if errorlevel 1 goto end
set "HERA_FEED=file"
set "HERA_FEED_FILE=%CD%\Hera-MNQ.jsonl"
set "HERA_DB=%CD%\local-paper.sqlite"
set "HERA_KILL=%CD%\STOP"
.venv\Scripts\python.exe daily.py
:end
pause
