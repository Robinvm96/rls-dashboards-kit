@echo off
rem Double-click to set up the RLS Dashboards kit on Windows.
rem It runs install.sh with Git Bash, which comes with Git for Windows (Claude Code needs it too).
setlocal
set "BASH=%ProgramFiles%\Git\bin\bash.exe"
if not exist "%BASH%" set "BASH=%LocalAppData%\Programs\Git\bin\bash.exe"
if not exist "%BASH%" (
  echo Git for Windows is missing. Installing it with winget...
  winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements
  set "BASH=%ProgramFiles%\Git\bin\bash.exe"
)
if not exist "%BASH%" (
  echo Please install Git for Windows from https://git-scm.com/download/win and double-click install.cmd again.
  pause
  exit /b 1
)
cd /d "%~dp0"
"%BASH%" install.sh
echo.
pause
