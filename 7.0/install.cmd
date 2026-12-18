@echo off
setlocal
cd /d "%~dp0"
if not exist ".codex-task-temp" mkdir ".codex-task-temp"
set "TEMP=%CD%\.codex-task-temp"
set "TMP=%TEMP%"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv
if not errorlevel 1 goto deps
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
 "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv .venv
) else (
 python -m venv .venv
)
if errorlevel 1 goto failed
:deps
.venv\Scripts\python.exe -c "import sys; assert sys.version_info >= (3,11), 'Install Python 3.12'"
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip check
if errorlevel 1 goto failed
echo Installed. Run start.cmd.
exit /b 0
:failed
echo Installation failed. Check Python 3.12 and network access above.
pause
exit /b 1
