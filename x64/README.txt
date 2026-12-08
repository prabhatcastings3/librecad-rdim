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

1.1.4-r18 (8 Dec 2026)  - add-on update
- DXF workbench: To Sketch button turns the chosen objects (or the whole drawing) into a Sketcher sketch
  with constraints, ready for Pad / Pocket in Part Design

1.1.4-r17 (8 Dec 2026)  - add-on update (or press Check for Update at the bottom right)
- New DXF workbench (workbench list, after TechDraw): LibreCAD style 2D drawing on FreeCAD's own drafting engine
  (already inside Lite, so almost no size added). Toolbars: File (New, Open, Insert, Save, Save As DXF),
  Draw (line, polyline, rectangle, circle, arc, 3-point arc, ellipse, polygon, spline, point),
  Modify (move, copy, rotate, scale, mirror, offset, trim/extend, fillet/chamfer, break, join, explode, stretch, edit),
  Annotate (dimension, text, leader, hatch), Layers, Snaps. Type coordinates in the task panel while drawing

1.1.4-r16 (8 Dec 2026)  - add-on update (or press Check for Update at the bottom right)
- Cut Face to Me fixed for stepped cut lines: turns about the long legs of the line you drew
  (e.g. a vertical cut turns about the vertical axis), never tips over on a short step; no roll

1.1.4-r15 (7 Dec 2026)  - add-on update (or press Check for Update at the bottom right)
- Cut Face to Me (3D Section bar): one click turns the piece(s) so the cut face looks straight at you in the
  current view; two pieces go side by side. Click one piece first to turn only that one. The Section Face hatch
  now turns and moves with the piece. Also in Rotate Pieces as the "Cut face to me" button
- Rotate Pieces: axis names now "Screen vertical (turn left-right)" and "Screen horizontal (tip toward you)";
  with nothing clicked it turns all pieces instead of stopping

1.1.4-r14 (7 Dec 2026)  - add-on update (or press Check for Update at the bottom right)
- Section Face (3D Section bar): shows / hides the cut surface with hatch lines in the 3D model, only where there is material.
  Linked: it follows the part and Edit Lines. Pieces go see-through while it shows
- Hatch: by material - Cast iron (ANSI31), Steel (ANSI32), Bronze / Brass (ANSI33), Aluminium (cross hatch);
  spacing automatic from part size or your own; angle 45 / 135 or any
- Face to Drawing: SECTION A-A with hatch on the A3 Prabhat Castings page, scale chosen to fit. Stepped cut lines are
  unfolded into one flat view (ISO 128). Export Page = PDF, DXF, SVG or Print
- Rotate Pieces: pick an edge / circle / face as the axis or a point to turn about; live slider preview, Apply keeps it
- Move Exact: move pieces a typed distance along X, Y, Z, the screen or a picked edge
- Typed cut lines: in the Type box on the Section bar, 40<90 (length<angle), @20,10 (right, up) or 40 (toward the mouse)
- Right-click any Lite toolbar: size Auto / Large / Medium / Small / Icons only
- Check for Update button at the bottom right: downloads and installs the newest add-on, then restart FreeCAD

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
