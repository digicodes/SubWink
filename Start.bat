@echo off
setlocal EnableExtensions DisableDelayedExpansion
title SubWink 1.2.0b3
if not exist "%~dp0app\main.py" (
    echo The app folder is missing. Extract the entire ZIP before running Start.bat.
    pause
    exit /b 1
)
cd /d "%~dp0app" || goto setup_failed
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" --version 2>&1 | findstr /b /r /c:"Python 3\.1[012]\." >nul
    if not errorlevel 1 goto dependencies
)

set "PY_CMD="
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 --version 2>&1 | findstr /b /c:"Python 3.12." >nul
    if not errorlevel 1 set "PY_CMD=py -3.12"
    if not defined PY_CMD (
        py -3.11 --version 2>&1 | findstr /b /c:"Python 3.11." >nul
        if not errorlevel 1 set "PY_CMD=py -3.11"
    )
    if not defined PY_CMD (
        py -3.10 --version 2>&1 | findstr /b /c:"Python 3.10." >nul
        if not errorlevel 1 set "PY_CMD=py -3.10"
    )
)

if not defined PY_CMD (
    where python >nul 2>&1
    if not errorlevel 1 (
        for %%V in (3.10 3.11 3.12) do (
            python --version 2>&1 | findstr /b /c:"Python %%V." >nul
            if not errorlevel 1 if not defined PY_CMD set "PY_CMD=python"
        )
    )
)

if not defined PY_CMD (
    where py >nul 2>&1
    if not errorlevel 1 (
        echo Installing Python 3.12 with Python Install Manager...
        py install 3.12
        py -3.12 --version 2>&1 | findstr /b /c:"Python 3.12." >nul
        if not errorlevel 1 set "PY_CMD=py -3.12"
    )
)

if not defined PY_CMD (
    where winget >nul 2>&1
    if errorlevel 1 goto no_python
    echo Installing Python 3.12 with Windows Package Manager...
    winget install --id Python.Python.3.12 --exact --scope user
    if errorlevel 1 goto install_failed
    if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set PY_CMD="%LocalAppData%\Programs\Python\Python312\python.exe"
    if not defined PY_CMD if exist "%ProgramFiles%\Python312\python.exe" set PY_CMD="%ProgramFiles%\Python312\python.exe"
    if not defined PY_CMD goto restart_required
)

echo Preparing the SubWink environment...
%PY_CMD% -m venv .venv
if errorlevel 1 goto setup_failed
if not exist ".venv\Scripts\python.exe" goto setup_failed

:dependencies
if not exist ".venv\.requirements-installed-v5" (
    echo Installing dependencies. First-time setup may take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 goto setup_failed
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto setup_failed
    echo ready>".venv\.requirements-installed-v5"
)

if not exist ".venv\.ocr-windows-v1" (
    echo Preparing Windows OCR support...
    ".venv\Scripts\python.exe" -m pip install --only-binary=:all: --retries 1 --timeout 8 -r windows-ocr.txt
    if errorlevel 1 (
        echo Windows OCR is unavailable. Continuing with RapidOCR.
    ) else (
        echo ready>".venv\.ocr-windows-v1"
    )
)

if not exist ".venv\.subwink-ready" (
    ".venv\Scripts\python.exe" -E -s -c "import PySide6.QtSvg, cv2, numpy, mss, langdetect, rapidocr_onnxruntime, ctranslate2, argostranslate.package"
    if errorlevel 1 goto setup_failed
    echo ready>".venv\.subwink-ready"
    if errorlevel 1 goto setup_failed
)
if /i "%~1"=="--setup-only" exit /b 0
echo Starting SubWink 1.2.0b3...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo.
    echo SubWink closed unexpectedly. See the error above.
    pause
)
exit /b

:no_python
echo Python is missing. Install Python 3.12 x64 and run Start.bat again.
pause
exit /b 1

:install_failed
echo Could not install Python. Check your internet connection and installation permissions.
pause
exit /b 1

:restart_required
echo Python was installed. Close this window and run Start.bat again.
pause
exit /b 1

:setup_failed
echo Setup failed. Check the error above and run Start.bat again.
pause
exit /b 1
