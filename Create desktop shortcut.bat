@echo off
rem Puts a "TED Studio" shortcut with the app icon on your desktop.
cd /d "%~dp0"
set "PYW="
for /f "delims=" %%p in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%p"
if not defined PYW for /f "delims=" %%p in ('where pyw 2^>nul') do if not defined PYW set "PYW=%%p"
if not defined PYW (
  echo Python 3 was not found. Install it from https://www.python.org/downloads/ first.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\TED Studio.lnk');" ^
  "$s.TargetPath='%PYW%';" ^
  "$s.Arguments='\"%~dp0TedStudio.pyw\"';" ^
  "$s.WorkingDirectory='%~dp0';" ^
  "$s.IconLocation='%~dp0tedstudio\assets\icon.ico,0';" ^
  "$s.Description='TED Studio - PES 2021 team file editor';" ^
  "$s.Save()"
echo A "TED Studio" shortcut is now on your desktop.
pause
