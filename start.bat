@echo off
rem One-step launcher for Windows: double-click this file.
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (where python >nul 2>nul && (set PY=python) || (
  echo Python 3.9 or newer is required. Get it from https://www.python.org/downloads/ and run this again.
  pause & exit /b 1))
if not exist .venv\.installed (
  echo First run: setting things up, about a minute...
  %PY% -m venv .venv || (pause & exit /b 1)
  call .venv\Scripts\activate.bat
  python -m pip install --quiet --upgrade pip
  pip install --quiet . || (pause & exit /b 1)
  echo done> .venv\.installed
) else (
  call .venv\Scripts\activate.bat
)
rentmap %*
pause
