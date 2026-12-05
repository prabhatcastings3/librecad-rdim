FreeCAD Lite x64 - Built by A.S.P.
From FreeCAD 1.1.4, trimmed, with its own look. 64-bit Windows 10/11 only. No install.

Run: FreeCAD-Lite.bat (first run puts a "FreeCAD Lite" shortcut on your desktop).
Uses its own "user" settings folder; your normal FreeCAD is not touched.

Look: graphite and amber theme, gradient 3D view, amber selection, own splash,
icon, About box and "Built by A.S.P." badge in the status bar.

Lite toolbar (text under icons): Body, Sketch | Pad, Pocket, Hole, Revolve, Groove |
Fillet, Chamfer | Mirror, Linear and Polar pattern, Datum plane | Measure |
TechDraw Page (A3 company template), Page from template, View, Dimension, Quick Section.

Workbenches: Part Design, Sketcher, TechDraw.
Rarely used toolbars are hidden; their tools are still in the menus.
Python console and Report view are hidden: View > Panels to show them.
Removed: Assembly, BIM, CAM, FEM, Part workbench, Qt developer tools, NumPy, Shaft wizard.

1.1.4-r2 (5 Dec 2026)
- Every tool error shows a pop-up and is saved in user\Lite-log.txt
- Section: no unit errors, works on rotated views, finds free space on the sheet, one letter list (no I O Q), checks the cut line crosses the part, half section updates with the model
- 2 Views to 3D: outline first, holes / blind holes / bosses read from the other view, rotated PDFs, title block and dimensions ignored, scale read from the title block, 1st / 3rd angle, sketches inside a Body, new Body made active
- Version shown at the bottom right of the window
- Tested on real FreeCAD 1.1.4 before every release
