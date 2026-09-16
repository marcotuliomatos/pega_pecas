@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)
%PYTHON% -m pip install -e ".[build]"
if errorlevel 1 goto :error
%PYTHON% scripts\build_executable.py
if errorlevel 1 goto :error
echo.
echo Build concluido em dist\Pinca_Pecas\Pinca_Pecas.exe
exit /b 0
:error
echo.
echo Falha ao gerar o executavel.
pause
exit /b 1
