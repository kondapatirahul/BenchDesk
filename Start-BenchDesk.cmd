@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>&1
    if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
)
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto failed
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
"%PY%" -m flask --app app check-db || goto failed
"%PY%" first_run.py || goto failed
echo Open http://127.0.0.1:5000 in your browser. Press Ctrl+C to stop.
"%PY%" -m flask --app app run
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup or startup failed. Check the message above.
pause
exit /b 1
