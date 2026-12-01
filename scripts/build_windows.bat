@echo off
setlocal
uv run --no-project --python ">=3.11" "%~dp0build_windows.py"
exit /b %ERRORLEVEL%
