@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 -X utf8 preparer.py) else (python -X utf8 preparer.py)
echo.
pause
