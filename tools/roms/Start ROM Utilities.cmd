@echo off
rem Opens Kid-Boffo's ROM Utilities (no console window). The Windows package brings its own Python, in the runtime folder.
cd /d "%~dp0"
if exist "runtime\python\pythonw.exe" (
    start "" "runtime\python\pythonw.exe" "python\romtools-gui.pyw"
    exit /b
)
where pyw >nul 2>nul && (
    start "" pyw -3 "python\romtools-gui.pyw"
    exit /b
)
where pythonw >nul 2>nul && (
    start "" pythonw "python\romtools-gui.pyw"
    exit /b
)
echo Python is not on this computer. Either:
echo   - download the zip whose name ends in -windows: it runs without installing anything, or
echo   - install Python 3 from https://www.python.org/downloads/ and try again.
pause
