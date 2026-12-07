@echo off
rem FreeCAD Lite add-on installer - Built by A.S.P.
rem Double-click me. I find your FreeCAD Lite folder and copy the new tools into it.
setlocal
set "SRC=%~dp0"
if exist "%SRC%bin\freecad.exe" (
  echo These files are already inside the FreeCAD Lite folder. Nothing to copy.
  goto start
)
set "T="
if exist "C:\FreeCAD-Lite-x64-1.1.4\FreeCAD-Lite-x64\FreeCAD-Lite.bat" set "T=C:\FreeCAD-Lite-x64-1.1.4\FreeCAD-Lite-x64"
if not defined T for /d %%D in (C:\* D:\*) do if exist "%%D\FreeCAD-Lite-x64\FreeCAD-Lite.bat" set "T=%%D\FreeCAD-Lite-x64"
if not defined T for /d %%D in (C:\* D:\*) do if exist "%%D\FreeCAD-Lite.bat" if exist "%%D\bin\freecad.exe" set "T=%%D"
if not defined T (
  echo Could not find FreeCAD Lite.
  set /p "T=Paste the FreeCAD Lite folder path (the one with FreeCAD-Lite.bat) and press Enter: "
)
if not exist "%T%\bin\freecad.exe" (
  echo "%T%" is not a FreeCAD Lite folder. Nothing changed.
  pause
  exit /b 1
)
tasklist /FI "IMAGENAME eq freecad.exe" 2>nul | find /I "freecad.exe" >nul && (
  echo Please close FreeCAD first, then press any key.
  pause >nul
)
echo Installing into %T% ...
for %%M in (LiteUI QuickSection) do if exist "%T%\Mod\%%M\__pycache__" rmdir /s /q "%T%\Mod\%%M\__pycache__"
robocopy "%SRC%Mod" "%T%\Mod" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
  echo Copy failed. Run this file again, or extract the zip into %T% and choose Replace.
  pause
  exit /b 1
)
if exist "%SRC%FreeCAD-Lite.bat" copy /y "%SRC%FreeCAD-Lite.bat" "%T%\FreeCAD-Lite.bat" >nul
echo.
set "VER="
for /f "tokens=2 delims== " %%V in ('findstr /C:"LITE_VERSION =" "%T%\Mod\QuickSection\LiteCommon.py"') do set "VER=%%~V"
echo Done. FreeCAD Lite %VER% is installed.
echo The version shows at the bottom right of the FreeCAD window.
set "SRC=%T%\"
:start
echo.
choice /M "Start FreeCAD Lite now"
if errorlevel 2 exit /b 0
start "" "%SRC%FreeCAD-Lite.bat"
