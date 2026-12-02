@echo off
cd /d "%~dp0"
python -m fmlib app
if errorlevel 1 pause
