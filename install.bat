@echo off
rem Taskling installer: creates .venv, installs packages, adds shortcuts, then starts the widget.
rem Safe to run again (to update packages or change the start-with-Windows choice). Quit Taskling first.
setlocal
cd /d "%~dp0"
echo.
echo === Taskling installer ===
echo.

rem Find Python through the py launcher (tested versions first), then fall back to python on PATH.
set "PY="
where py >nul 2>nul
if not errorlevel 1 (
  for %%V in (3.12 3.13 3.11 3.10 3.14) do (
    if not defined PY (
      py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
    )
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python 3.10 - 3.13 was not found.
  echo Install it from https://www.python.org/downloads/windows/
  echo and tick "Add python.exe to PATH" in its installer, then run install.bat again.
  goto :fail
)
echo Using %PY%

if not exist ".venv\Scripts\python.exe" (
  echo Creating a private Python environment in .venv ...
  %PY% -m venv .venv || goto :fail
)
echo Installing packages, this can take a minute ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :fail

echo.
choice /c YN /m "Install optional Google Tasks sync (only needed to see tasks on your phone)"
if not errorlevel 2 (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-google.txt || goto :fail
)

set "STARTUP="
choice /c YN /m "Start Taskling automatically when Windows starts"
if not errorlevel 2 set "STARTUP=--startup"

".venv\Scripts\python.exe" shortcuts.py %STARTUP% || goto :fail

echo.
echo Done. Taskling is starting: look for the small orange tile at the top-right of your screen.
echo It opens on the settings page the first time. Shortcuts are on the Desktop and in the Start menu.
start "" ".venv\Scripts\pythonw.exe" taskling.py
pause
exit /b 0

:fail
echo.
echo Installation failed. See the messages above.
pause
exit /b 1
