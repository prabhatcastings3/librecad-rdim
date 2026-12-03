#!/bin/bash
set -e
cd FreeCAD
rm -rf doc
for m in AddonManager Arch Complete Draft Fem Idf Image Inspection MeshPart OpenSCAD Path Plot Points Raytracing ReverseEngineering Robot Ship Surface Test Mesh Start Web; do
  rm -rf "Mod/$m" "data/Mod/$m"
  rm -f lib/${m}.pyd lib/${m}Gui.pyd lib/${m}_d.pyd
done
rm -f lib/PathSimulator.pyd lib/area.pyd lib/DraftUtils.pyd
# Drawing: TechDraw needs Drawing.pyd, so keep the library, drop the workbench
rm -rf Mod/Drawing/Resources data/Mod/Drawing/Resources
rm -f Mod/Drawing/InitGui.py Mod/Drawing/InitGui.pyc data/Mod/Drawing/InitGui.py lib/DrawingGui.pyd
# Spreadsheet: TechDraw needs its library, so only hide the workbench
rm -f Mod/Spreadsheet/InitGui.py Mod/Spreadsheet/InitGui.pyc data/Mod/Spreadsheet/InitGui.py
cd bin
rm -f gmsh.exe ccx.exe pcl_*.dll vtk*.dll SMESH*.dll StdMeshers*.dll NETGENPlugin*.dll nglib*.dll med*.dll MEFISTO*.dll Driver*.dll SMDS.dll TKIVtk.dll TKIVtkDraw.dll
cd ..
cp -r ../QuickSection Mod/QuickSection
cp -r ../LiteUI Mod/LiteUI
cp ../FreeCAD-Lite.bat .
