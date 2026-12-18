@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call install.cmd
if not exist ".venv\Scripts\python.exe" exit /b 1
if not exist ".codex-task-temp" mkdir ".codex-task-temp"
set "TEMP=%CD%\.codex-task-temp"
set "TMP=%TEMP%"
set PYTHONUTF8=1
.venv\Scripts\python.exe -B -c "import pandas,statsmodels,docx,bs4,selenium,pyreadstat,pdfplumber; from backend.engine import defaults; defaults()"
if errorlevel 1 (
 echo Missing dependencies. Run install.cmd and check the error above.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -B server.py --open
if errorlevel 1 (
 echo Startup failed. Check the error above and whether port 8765 is busy.
 pause
 exit /b 1
)
