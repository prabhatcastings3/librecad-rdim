#!/bin/bash
set -e
cd FreeCAD
rm -rf doc
for m in AddonManager Arch Complete Draft Drawing Fem Idf Image Inspection MeshPart OpenSCAD Path Plot Points Raytracing ReverseEngineering Robot Ship Surface Test; do
  rm -rf "Mod/$m" "data/Mod/$m"
  rm -f lib/${m}.pyd lib/${m}Gui.pyd
done
rm -f lib/PathSimulator.pyd lib/area.pyd lib/DraftUtils.pyd
cd bin
rm -f gmsh.exe ccx.exe pcl_*.dll vtk*.dll SMESH*.dll StdMeshers*.dll NETGENPlugin*.dll nglib*.dll med*.dll MEFISTO*.dll Driver*.dll
cd ..
cp -r ../QuickSection Mod/QuickSection
