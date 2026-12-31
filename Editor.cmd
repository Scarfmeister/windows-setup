@echo off
setlocal
cd /d "%~dp0"
if not exist build\venv\Scripts\pythonw.exe (
  echo Run the editor setup commands in README.md first.
  pause
  exit /b 1
)
start "" "build\venv\Scripts\pythonw.exe" -m editor %*
