@echo off
rem FreeCAD Lite launcher: keeps its own settings, separate from your other FreeCAD
set "FREECAD_USER_HOME=%~dp0user"
if not exist "%FREECAD_USER_HOME%" mkdir "%FREECAD_USER_HOME%"
start "" "%~dp0bin\FreeCAD.exe"
