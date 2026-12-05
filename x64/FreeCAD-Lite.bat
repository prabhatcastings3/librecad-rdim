@echo off
rem FreeCAD Lite x64 - Built by A.S.P.
rem Own settings folder, separate from your normal FreeCAD
set "FREECAD_USER_HOME=%~dp0user"
set "FREECAD_LITE=1"
if not exist "%FREECAD_USER_HOME%" mkdir "%FREECAD_USER_HOME%"
(echo ok> "%FREECAD_USER_HOME%\write.tmp") 2>nul || (
  echo FreeCAD Lite cannot write to "%FREECAD_USER_HOME%".
  echo Move the FreeCAD Lite folder to C:\ ^(not Program Files^) and start again.
  pause
  exit /b 1
)
del "%FREECAD_USER_HOME%\write.tmp" 2>nul
rem First run: make a "FreeCAD Lite" shortcut with the Lite icon on the desktop
if not exist "%FREECAD_USER_HOME%\shortcut.done" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\FreeCAD Lite.lnk');$s.TargetPath='%~dp0FreeCAD-Lite.bat';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0Mod\LiteUI\brand\icon.ico';$s.WindowStyle=7;$s.Description='FreeCAD Lite - Built by A.S.P.';$s.Save()" >nul 2>&1
  echo done> "%FREECAD_USER_HOME%\shortcut.done"
)
start "" "%~dp0bin\freecad.exe"
