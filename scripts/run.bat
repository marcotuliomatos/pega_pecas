@echo off
setlocal
set "PYTHONPATH=%~dp0..\src;%PYTHONPATH%"
if defined VIRTUAL_ENV (
    "%VIRTUAL_ENV%\Scripts\python.exe" -m pega_pecas
) else (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m pega_pecas
    ) else (
        py -3 -m pega_pecas
    )
)
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
