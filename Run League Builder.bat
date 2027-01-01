@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (
  start "" pythonw -m fmlib app
  exit /b
)
python -m fmlib app
if errorlevel 1 pause
