# -*- coding: utf-8 -*-
# ASP Model commands - Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui

_HERE = os.path.dirname(os.path.abspath(__file__))


def _ic(n):
    return os.path.join(_HERE, 'icons', n + '.svg')


class _Cmd(object):
    def __init__(self, fn, text, tip, icon, need_doc=False, name=''):
        self.fn, self.text, self.tip, self.icon, self.need_doc, self.name = fn, text, tip, icon, need_doc, name

    def GetResources(self):
        return {'Pixmap': _ic(self.icon), 'MenuText': self.text, 'ToolTip': self.tip}

    def IsActive(self):
        return App.ActiveDocument is not None if self.need_doc else True

    def Activated(self):
        import ASPGui
        ASPGui.finish_task(self.name)      # r28: an open task panel is finished first, so this tool runs now
        ASPGui.guard(self.text, getattr(ASPGui, self.fn))


# (command, function, text, tip, icon, needs an open part)
COMMANDS = (
    ('ASP_Block', 'run_block', 'Block', 'Block, cylinder, tube, cone or plate by sizes - goes into a Body by itself', 'block', False),
    ('ASP_Cylinder', 'run_cylinder', 'Cylinder', 'Cylinder by diameter and height, in a Body', 'cylinder', False),
    ('ASP_SketchOnFace', 'run_sketch_on_face', 'Sketch',
     'Click a face, sketch on it (nothing clicked: pick a plane). A part outside a Body is put in one (no copy question). Face edges are ready to snap to.',
     'sketchface', True),
    ('ASP_SnapEdges', 'run_snap_edges', 'Snap to Edges', 'All edges of the sketch face become yellow lines to snap to', 'snapedges', True),
    ('ASP_TypedPoint', 'run_typed_point', 'Typed Points', 'Draw by typing: x,y  @dx,dy  length<angle', 'typedpoint', True),
    ('ASP_CloseSketch', 'run_close_sketch', 'Close & Fix Sketch', 'Close small gaps, tie the points to the face edges', 'closesketch', True),
    ('ASP_EndCut', 'run_endcut', 'End Cut', 'Click the end face, type 17 deg or 26.416 mm in at the top. No sketch.', 'endcut', True),
    ('ASP_Slot', 'run_slot', 'Slot / Step / Pocket', 'Click a face, type length, width, depth (pocket: slant angle, corner radius). No sketch.', 'slot', True),
    ('ASP_Groove', 'run_groove', 'Groove', 'Square, Round or V groove along a drawing, a line or an edge (Draw on Face a line, then Close)', 'groove', True),
    ('ASP_PushPull', 'run_pushpull', 'Push / Pull', 'Click a face, type + to add or - to remove material', 'pushpull', True),
    ('ASP_Holes', 'run_holes', 'Holes & Bolt Pattern',
     'Drilled, tapped (metric, UNC incl. 1.25-7), helicoil core, counterbore, spotface. Typed positions or a grid.', 'holes', True),
    ('ASP_Library', 'run_library', 'Feature Library', 'Helicoil core, lifting lug, riser pad, mounting slot, bolt boss, your own',
     'library', True),
    ('ASP_LibrarySave', 'run_library_save', 'Save to Library', 'Save the selected hole / slot / pad sizes for next time', 'librarysave', True),
    ('ASP_RadiusAll', 'run_radiusall', 'Radius All Edges', 'One radius on every edge, pick the ones to keep sharp. Ready sizes R1 R2 R5', 'radiusall', True),
    ('ASP_ChamferAll', 'run_chamferall', 'Chamfer', '45 deg chamfer on every edge, pick the ones to keep sharp. Ready sizes 0.5 1 2', 'chamfer', True),
    ('ASP_RepeatLast', 'run_repeat', 'Repeat Last', 'Click a new face: the last cut (pocket, slot, holes, end cut, push/pull) again, same sizes', 'repeat', True),
    ('ASP_Theme', 'run_theme', 'Theme', 'Lite Graphite or FreeCAD Default colours', 'theme', False),
    ('ASP_CastDraft', 'run_castdraft', 'Draft for Casting', 'Taper all side faces for the foundry pattern', 'castdraft', True),
    ('ASP_Shell', 'run_shell', 'Shell', 'Hollow the part, pick faces to leave open', 'shell', True),
    ('ASP_Rib', 'run_rib', 'Rib', 'A rib from a line to the part, type the thickness', 'rib', True),
    ('ASP_MirrorHalf', 'run_mirrorhalf', 'Mirror Half', 'Model half, mirror to the whole part', 'mirrorhalf', True),
    ('ASP_Combine', 'run_combine', 'Combine Bodies', 'Add, subtract or keep common between two bodies', 'combine', True),
    ('ASP_Pattern', 'run_pattern', 'Pattern', 'Repeat a feature: line, grid, round, along a curve', 'pattern', True),
    ('ASP_Sweep', 'run_sweep', 'Sweep', 'Section along a path', 'sweep', True),
    ('ASP_Loft', 'run_loft', 'Loft', 'Solid through sections', 'loft', True),
    ('ASP_Revolve', 'run_revolve', 'Revolve', 'Profile round an axis', 'revolve', True),
    ('ASP_Thread', 'run_thread', 'Helix / Thread', 'Modelled thread (metric or UNC)', 'thread', False),
    ('ASP_Pipe', 'run_pipe', 'Pipe', 'Pipe or bar along a centre line', 'pipe', True),
    ('ASP_Surface', 'run_surface', 'Surface from Curves', 'Ruled / through curves / filled surface, thickened to a solid', 'surface', True),
    ('ASP_CheckFix', 'run_checkfix', 'Check & Fix',
     'Open sketches, parts outside a Body, failed features, thin walls - fixed or explained in one line', 'checkfix', True),
    ('ASP_History', 'run_history', 'Edit History', 'Your steps in plain words. Click to change one. Red = failed.', 'history', False),
    ('ASP_Sizes', 'run_sizes', 'Sizes', 'Sizes of the clicked feature: change a number, the part follows', 'sizes', False),
    ('ASP_ModelGuide', 'run_guide', 'Model Guide', 'Picture steps: Base shape - Cut - Holes - Finish', 'guide', False),
    ('ASP_DrawingHelper', 'run_drawing', 'Drawing to Model',
     'Open the PDF / DXF beside the model, click a dimension to put it in the size box (inch -> mm)', 'drawing', False),
    ('ASP_ImportFix', 'run_import', 'Import & Fix', 'Open STEP / IGES / STL / DXF, repair, make solid, put in a Body', 'import', False),
    ('ASP_CommandSearch', 'run_search', 'Find a Tool', 'Type a tool name and press Enter (Space in the 3D view)', 'search', False),
    ('ASP_DrawOnFace', 'run_draw_on_face', 'Draw on Face',
     'Click a flat face, draw a closed shape, then Pull Out (add) or Push In (remove) by a typed depth', 'sketchface', True),
    ('ASP_SimpleMode', 'run_simple_mode', 'Simple Mode',
     'Switch between the big everyday buttons and all ASP Model tabs', 'smart', False),
    ('ASP_HelpStrip', 'run_help_strip', 'Help Strip', 'Show or hide the help strip at the bottom', 'guide', False),
    ('ASP_PieSettings', 'run_pie_settings', 'Pie Menu Settings', 'Pick the 8 tools of the right-click pie menu', 'pie', False),
)

for _c, _fn, _t, _tip, _icon, _doc in COMMANDS:
    Gui.addCommand(_c, _Cmd(_fn, _t, _tip, _icon, _doc, _c))
