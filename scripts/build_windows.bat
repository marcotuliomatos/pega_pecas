@echo off
setlocal
set "SCRIPT_DIR=%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)

%PYTHON% "%SCRIPT_DIR%build_nuitka.py"
if errorlevel 1 goto :error

echo.
echo Build concluido em dist\Pega_Pecas\Pega_Pecas.exe
exit /b 0

:error
echo.
echo Falha ao gerar o executavel com Nuitka.
pause
exit /b 1
