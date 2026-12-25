@echo off
rem Opens Kid-Boffo's ROM Utilities, the window for the ROM tools (no console window).
start "" "%SystemRoot%\System32\conhost.exe" --headless "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0Start-RomGui.ps1"
