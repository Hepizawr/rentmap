@echo off
rem rentmap launcher for Windows. Downloads the app into %USERPROFILE%\rentmap (first run only),
rem sets it up and opens it in your browser. Safe to run again any time.
setlocal
set "APP=%USERPROFILE%\rentmap"
set "URL=https://github.com/boychukmk/rentmap/archive/refs/heads/main.zip"
echo == rentmap ==
if not exist "%APP%\start.bat" (
  echo Downloading rentmap into %APP% ...
  powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $t=Join-Path $env:TEMP 'rentmap-dl'; if(Test-Path $t){Remove-Item $t -Recurse -Force}; New-Item $t -ItemType Directory | Out-Null; Invoke-WebRequest '%URL%' -OutFile (Join-Path $t 'r.zip'); Expand-Archive (Join-Path $t 'r.zip') $t; Move-Item (Join-Path $t 'rentmap-main') '%APP%'; Remove-Item $t -Recurse -Force" || (
    echo Download failed. Check your internet connection.
    pause & exit /b 1)
)
cd /d "%APP%"
where py >nul 2>nul || where python >nul 2>nul || (
  echo Python 3.9 or newer is required. Trying to install it with winget...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo If the install succeeded, close this window and run this file again.
  start "" "https://www.python.org/downloads/"
  pause & exit /b 1)
call start.bat
