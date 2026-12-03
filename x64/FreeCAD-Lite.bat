@echo off
rem FreeCAD Lite x64 launcher: own settings folder, separate from your normal FreeCAD
set "FREECAD_USER_HOME=%~dp0user"
set "FREECAD_LITE=1"
if not exist "%FREECAD_USER_HOME%" mkdir "%FREECAD_USER_HOME%"
start "" "%~dp0bin\freecad.exe"
