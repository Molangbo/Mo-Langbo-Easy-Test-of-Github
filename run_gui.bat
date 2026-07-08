@echo off
setlocal
chcp 65001 >nul

cd /d "%~dp0"
echo Current directory:
echo %cd%
echo.

if exist ".venv\Scripts\python.exe" (
    echo Starting GUI with local virtual environment...
    ".venv\Scripts\python.exe" -u tts_gui.py
    goto after_run
)

where python >nul 2>nul
if %errorlevel%==0 (
    echo Starting GUI with Python command: python
    python -u tts_gui.py
    goto after_run
)

where py >nul 2>nul
if %errorlevel%==0 (
    echo Python command was not found. Trying launcher: py
    py -u tts_gui.py
    goto after_run
)

echo Python was not found.
echo Please install Python 3.10 or newer, then run:
echo python -m pip install -r requirements.txt
goto end

:after_run
set "EXIT_CODE=%errorlevel%"
echo.
if not "%EXIT_CODE%"=="0" (
    echo GUI failed to start or exited with an error. Please read the message above.
) else (
    echo GUI closed.
)

:end
echo.
pause
