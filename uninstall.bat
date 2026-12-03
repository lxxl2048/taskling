@echo off
rem Removes Taskling's shortcuts (Desktop, Start menu, start-with-Windows). Quit Taskling first.
rem Your tasks and settings are kept in %LOCALAPPDATA%\Taskling.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo .venv was not found, so the shortcuts could not be removed automatically.
  echo Delete "Taskling" from your Desktop, Start menu and shell:startup folder by hand.
  goto :end
)
".venv\Scripts\python.exe" shortcuts.py --remove
echo.
echo Shortcuts removed.
echo To remove the program, delete this folder.
echo Your tasks and settings are in "%LOCALAPPDATA%\Taskling". Delete that folder too if you no longer need them.
:end
pause
