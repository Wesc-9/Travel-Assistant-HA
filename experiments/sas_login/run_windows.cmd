@echo off
setlocal
cd /d "%~dp0..\.."

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher ^(py^) was not found.
  echo Install Python 3.11+ from https://www.python.org/downloads/windows/
  echo Then run this file again.
  pause
  exit /b 2
)

if not exist .sas-login-venv\Scripts\python.exe (
  py -3 -m venv .sas-login-venv
  if errorlevel 1 goto failed
)

.sas-login-venv\Scripts\python.exe -m pip install --disable-pip-version-check playwright
if errorlevel 1 goto failed

.sas-login-venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto failed

echo.
echo This check uses a separate, temporary browser session.
echo Never paste SAS login credentials into the terminal or GitHub.
echo.
.sas-login-venv\Scripts\python.exe experiments\sas_login\browser_probe.py
echo.
echo Test completed. Copy only the RESULT section, without personal information.
pause
exit /b 0

:failed
echo Could not prepare Python/Playwright for the test.
pause
exit /b 1
