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

1.1.4-r13 (7 Dec 2026)  - add-on update
- Toolbars fit in one line: icons and text get smaller step by step to fit the window width (also when you resize).
  If still too wide, the Lite bars show icons only (names in the tooltip)

1.1.4-r12 (7 Dec 2026)  - add-on update: FreeCAD-Lite-Addon.zip, run Install-Lite-Addon.bat
- 3D Section: Rotate Pieces on the Section bar. Turn the selected pieces (or all) about the screen axes, X, Y, Z or your own axis,
  by any degree (minus = other way). Each piece about its own centre, or all together. Turn back, Reset, Ctrl+Z undo

1.1.4-r11 (7 Dec 2026)
- 3D Section snaps work on EVERY edge of the model (also edges behind faces), not only the face under the mouse
- Several snaps near the mouse: press N or Tab (or Next Snap) to step to the one you want; the snapped edge lights up blue
- Right-click ends a line; click anywhere to start the next one. Backspace with no line open reopens the last line
- Enter / Finish checks the lines make one joined path. Gap, branch, T joint, crossing, going back or closed loop:
  a pop-up says what to correct and a red cross shows where; you stay in drawing to fix it

1.1.4-r2 (5 Dec 2026)
- Every tool error shows a pop-up and is saved in user\Lite-log.txt
- Section: no unit errors, works on rotated views, finds free space on the sheet, one letter list (no I O Q), checks the cut line crosses the part, half section updates with the model
- 2 Views to 3D: outline first, holes / blind holes / bosses read from the other view, rotated PDFs, title block and dimensions ignored, scale read from the title block, 1st / 3rd angle, sketches inside a Body, new Body made active
- Version shown at the bottom right of the window
- Tested on real FreeCAD 1.1.4 before every release
