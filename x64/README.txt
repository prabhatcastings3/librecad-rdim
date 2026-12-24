FreeCAD Lite x64 - Built by A.S.P.
From FreeCAD 1.1.4, trimmed, with its own look. 64-bit Windows 10/11 only. No install.

Run: FreeCAD-Lite.bat (first run puts a "FreeCAD Lite" shortcut on your desktop).
Uses its own "user" settings folder; your normal FreeCAD is not touched.

Look: graphite and amber theme, gradient 3D view, amber selection, own splash,
icon, About box and "Built by A.S.P." badge in the status bar.

Lite toolbar (text under icons): Body, Sketch | Pad, Pocket, Hole, Revolve, Groove |
Fillet, Chamfer | Mirror, Linear and Polar pattern, Datum plane | Measure |
TechDraw Page (A3 company template), Page from template, View, Dimension, Quick Section.

Workbenches: ASP Model (start), Part Design, Sketcher, TechDraw, DXF.
Rarely used toolbars are hidden; their tools are still in the menus.
Python console and Report view are hidden: View > Panels to show them.
Removed: Assembly, BIM, CAM, FEM, Part workbench, Qt developer tools, NumPy, Shaft wizard.

1.1.4-r31 (24 Dec 2026)  - add-on update (or Check for Update)
  The workbench picker is back on the top bar in ASP Model, so you can switch to
  Sketcher, Part Design, TechDraw and the rest at any time.

1.1.4-r26 (11 Dec 2026)  - add-on update (or Check for Update)
  New ASP Model workbench: every 3D modelling tool in one place. It is the start workbench.
  Tabs at the top: Shape | Sketch | Cut | Holes | Curves | Finish | Check | Drawing.
  Under the tabs a Smart tools bar changes with what you click (face, edge, sketch, nothing).
  Space in the 3D view = Find a Tool (type "hole", Enter). Right-click in 3D = pie menu with
  8 tools (middle button = the normal menu; Check > Pie Menu Settings to change the 8 tools).
  How to model a part in 4 steps (Model Guide panel on the right shows the same):
  1. Base shape: Block / Cylinder (type sizes) or Shape Maker > Ribbed Block, or Import & Fix
     (STEP, IGES, STL mesh -> solid, DXF). The shape goes into a Body by itself, so sketches,
     pockets and holes on its faces never ask "make independent copy".
     Ribbed Block: new "Round top and grooves run along Length / Width" with a preview arrow.
  2. Cut (no sketch needed): click the face, type the sizes.
     End Cut: 17 deg from vertical, or 26.416 mm in at the top. Slot / Step / Pocket by width,
     length, depth and position. Groove: V, U, square or dovetail along an edge or a line.
     Push / Pull: + adds, - removes material on a face.
  3. Holes: drilled, tapped (metric, UNC incl. 1.25-7), helicoil core, counterbore, spotface.
     One hole (X, Y), a typed list (38.1,50; -38.1,50) or a grid (2 x 2 at 38.1 x 101.6).
     Feature Library: helicoil core 1.25-7, lifting lug, riser pad, mounting slot, bolt boss,
     and your own (select one of your holes, Save to Library).
  4. Finish: Radius All Edges (pick edges to keep sharp), Draft for Casting, Shell, Rib,
     Mirror Half. Curves tab: Sweep, Loft, Revolve, Helix/Thread, Pipe, Surface from Curves,
     Pattern (line, grid, round, along a curve), Combine Bodies (add / subtract / common).
  Check tab: Check & Fix finds open sketches, parts outside a Body, failed features and thin
  walls and fixes or explains each in one line. Edit History lists your steps in plain words
  (red = failed, double-click to change). Sizes shows the sizes of what you click, also in 3D.
  Sketch tab: Sketch (click a face) puts the face edges in as yellow lines to snap to; the
  Easy Sketch panel takes typed points (x,y  @dx,dy  50<17) and closes gaps.
  Drawing tab: Drawing to Model opens the PDF/DXF beside the model; click a size box, then a
  dimension on the drawing - the number goes in (tick Inch for x 25.4).
  Every ASP feature stays in the tree: double-click it to change its sizes later.
  The Lite toolbars stay as they were in Part Design and the other workbenches.

1.1.4-r25 (10 Dec 2026)  - add-on update (or Check for Update)
  Toolbars:
  - Bigger buttons (up to 32 px icons, 9.5 pt text) when the window has room.
  - No more hidden buttons behind the >> arrow: buttons that do not fit go to a second
    row right under their own toolbar. Buttons never get smaller than a readable size
    in Auto. Right-click a Lite toolbar to choose Large / Medium / Small / Icons only.
  - The new Shop Tools (Close Outline, Bore from Section, Fit Limits, Auto Balloon,
    Operation Sheet, Raw Casting, Batch Export) have their own clear icons.

1.1.4-r24 (10 Dec 2026)  - add-on update (or Check for Update)
  New Shop Tools button (Lite toolbar) with 7 tools. Pick things first, then press the tool.
  - Close Outline: click a PDF/DXF view whose outline is open (Ctrl+click two points to
    join them by hand). Thin casting edges are followed, gaps joined, near-miss corners
    run to the line. Red rings show any end still open. Load PDF now does this by itself.
  - Bore from Section: click the section view (+ its centre line if you like), the part
    and the round edge of the bore mouth. All bores and steps become one turned cut.
    Or make the whole turned part from the section.
  - Fit Limits: type 80 F7 / 37 N7 / 25 h6 and see the limits (ISO 286, up to 500 mm).
    Click a drawing dimension first and type only F7 to put the fit and limits on it.
  - Auto Balloon: numbers every dimension on the page with a balloon and saves an
    inspection sheet (Excel + PDF) with nominal, limits and blank actual columns.
  - Operation Sheet: click the machined part; get the steps (face, drill, tap, bore per side,
    with sizes, quantity and tool) as PDF + Excel. Check and edit before use.
  - Raw Casting: Ctrl+click the machined faces, type the allowance (and hole size to fill);
    get the as-cast part with as-cast and machined weight.
  - Batch Export: every page of the file to PDF and DXF, named by drawing number.
  Fit Limits, Auto Balloon and Batch Export are also on the Lite Drawing toolbar.

1.1.4-r23 (10 Dec 2026)  - add-on update (or Check for Update)
  2 or 3 Views to 3D, Load PDF (all views) reads real shop drawings better:
  - Finds the outline line width by itself; stamps and logos no longer confuse it.
  - Leaves out text drawn as lines, dimensions, hatching, centre lines,
    the title block and 3D pictures (iso views). Section views are marked
    "(section)" and are not used unless you pick them.
  - Views are numbered on the sheet (View 1, View 2...) so you can check them.
  - Tiny gaps in an outline are bridged. If a view still has no closed outline
    (casting edges drawn thin), you get a plain message saying what to do.

1.1.4-r22 (9 Dec 2026)  - add-on update (or Check for Update)
  Shape Maker made easier:
  - Shape Maker button opens a start window with big picture buttons.
  - New Ribbed Block: type sizes only, no sketch (length, width, height, round
    top, grooves, pitch, groove width and depth, end taper, blend, chamfer).
    Sizes stay editable in the tree.
  - Every tool has numbered steps with Pick buttons: press Pick, click in 3D.
    No need to select before opening, no Ctrl+click. The 3D view stays usable.
  - Auto-fix: gaps up to 0.5 mm in a profile are closed by themselves; a bigger
    gap is named with its size and place. Curve Blend uses a safe size by itself.
  - Presets: save your numbers under a name and load them again with one click.

1.1.4-r21 (8 Dec 2026)  - add-on update (or Check for Update)
  New Shape Maker button on the Lite toolbar (next to Fillet, Chamfer):
  - Turned Profile: select a closed half profile (+ axis line, + block or part).
    It is turned around the axis and cut from / added to / kept common with the
    part, or with a new block (width, below and above the axis).
  - Taper Face: click faces, type an angle. Base face = bottom unless you pick one.
  - Curve Blend: click two faces (or the edge between them): round join.
    Too big a radius shows the largest one that fits. Smooth = largest that fits.
  - Profile Loft: start shape + end shape (+ any between): solid between them.
  - 2 or 3 Views to 3D: optional third (side) view.
  Every tool shows a live preview; values stay editable in the tree.

1.1.4-r20 (8 Dec 2026)  - add-on update (or Check for Update)
  Fixes found while recording the tutorial video on real FreeCAD:
  - DXF to Sketch, Open DXF, Page to DXF, DXF on Page: no more FreeCAD import
    pop-up; DXF lines always come in as editable lines.
  - Pattern Maker: profiles with holes now make the tapered pattern block
    (lines and circles stay exact when scaled for shrinkage).

1.1.4-r19 (8 Dec 2026)  - add-on update (or Check for Update)
DXF workbench made easy:
- One DXF toolbar with drop-downs: File, Draw, Modify, Annotate, Layers, To Sketch, Profile Check, Shop, Links.
  Snaps on their own small bar.
- Command line at the bottom (LibreCAD): l line, pl polyline, rec, c circle, a arc, m move, co copy, ro rotate,
  sc scale, mi mirror, o offset, tr trim, f fillet, br break, j join, x explode, d dim, t text, h hatch,
  ts to sketch, pc profile check, pm pattern, w weight, u undo, z zoom.
  Points: 20,10 = absolute, @20,10 = from last point, @40<30 = 40 long at 30 deg, 40 = 40 toward the mouse,
  a number in Circle = radius. Space = repeat last command, Esc = cancel.
- Opens ready: top view, XY plane, grid, usual snaps on, shop layers (Outline, Centre, Hidden, Dimension,
  Text, Hatch, Pattern) with Outline active. Dimension look same as TechDraw (3.5 mm text, 2.5 mm arrows).
- To Sketch checks the profile first (red dots = open ends / double lines), goes into the active Body,
  and stays linked: edit the DXF lines and the sketch and Pad follow.
- Hatch (Cast iron, Steel, Bronze, Aluminium), Make Block.
- Shop: Pattern Maker (finished profile or part + machining allowance + shrinkage, optional block with
  draft angle) and Casting Weight (part, plate x thickness, or turned profile; + runners %).
DXF Links button on the Lite toolbar (works in every workbench):
- Part Design: Draw on Face (pick face, draw, Done = sketch + Pad), DXF to Sketch, DXF to Holes.
- Sketcher: Edit Sketch in DXF (Trim, Offset, Fillet..., Done puts it back), Sketch to DXF.
- TechDraw: Page to DXF (editable), DXF on Page (linked, updates when the DXF is saved), Refresh.
- Section: Cut Line from DXF, Section to DXF (cut face with hatch).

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
