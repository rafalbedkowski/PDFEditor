@echo off
setlocal
set "PDF_EDITOR_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PDF_EDITOR_PYTHON%" (
    echo Brakuje lokalnego srodowiska testowego. Uruchom setup.ps1.
    pause
    exit /b 1
)
"%PDF_EDITOR_PYTHON%" "%~dp0app.py"
if errorlevel 1 pause
