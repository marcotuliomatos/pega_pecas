@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -m pinca_pecas
) else (
    python -m pinca_pecas
)
if errorlevel 1 pause
endlocal
