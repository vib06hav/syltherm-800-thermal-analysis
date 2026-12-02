@echo off
setlocal
cd /d "%~dp0"
"..\.venv\Scripts\python.exe" -u run_comparison.py %*
exit /b %ERRORLEVEL%
