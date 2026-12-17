@echo off
rem Puts a "TED Studio" shortcut on your desktop that opens TED Studio.exe.
cd /d "%~dp0"
if not exist "%~dp0TED Studio.exe" (
  echo TED Studio.exe is missing from this folder.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\TED Studio.lnk');" ^
  "$s.TargetPath='%~dp0TED Studio.exe';" ^
  "$s.WorkingDirectory='%~dp0';" ^
  "$s.IconLocation='%~dp0TED Studio.exe,0';" ^
  "$s.Description='TED Studio - PES 2021 team file editor';" ^
  "$s.Save()"
echo A "TED Studio" shortcut is now on your desktop.
pause
