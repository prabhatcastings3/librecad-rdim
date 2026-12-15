# DXF workbench GUI: one toolbar with drop-downs, LibreCAD command line, Done bar, links to the
# other workbenches (DXF Links button on the Lite toolbar). Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui

HERE = os.path.dirname(os.path.abspath(__file__))
WB = 'DXFWorkbench'

# ---------------------------------------------------------------- what goes where
GROUPS = [
    ('DXF_FileTools', 'File', 'New, open, insert and save DXF',
     ['DXF_New', 'DXF_Open', 'DXF_Insert', 'DXF_Save', 'DXF_SaveAs']),
    ('DXF_DrawTools', 'Draw', 'Line, polyline, rectangle, circle, arc, ellipse, polygon, spline, point',
     ['Draft_Line', 'Draft_Wire', 'Draft_Rectangle', 'Draft_Circle', 'Draft_Arc', 'Draft_Arc_3Points',
      'Draft_Ellipse', 'Draft_Polygon', 'Draft_BSpline', 'Draft_Point']),
    ('DXF_ModifyTools', 'Modify', 'Move, copy, rotate, scale, mirror, offset, trim, fillet, break, join, explode',
     ['Draft_Move', 'DXF_Copy', 'Draft_Rotate', 'Draft_Scale', 'Draft_Mirror', 'Draft_Offset', 'Draft_Trimex',
      'Draft_Fillet', 'Draft_Split', 'Draft_Join', 'Draft_Downgrade', 'Draft_Stretch', 'Draft_Edit']),
    ('DXF_AnnotateTools', 'Annotate', 'Dimension, text, leader, hatch, block',
     ['Draft_Dimension', 'Draft_Text', 'Draft_Label', 'DXF_Hatch', 'DXF_MakeBlock', 'Draft_Clone']),
    ('DXF_LayerTools', 'Layers', 'Shop layers and layer tools',
     ['DXF_ShopLayers', 'Draft_LayerManager', 'Draft_AddToLayer', 'Draft_Layer', 'Draft_SetStyle']),
    ('DXF_ShopTools', 'Shop', 'Pattern maker and casting weight',
     ['DXF_PatternMaker', 'DXF_CastingWeight']),
]
MAIN_BAR = ['DXF_FileTools', 'DXF_DrawTools', 'DXF_ModifyTools', 'DXF_AnnotateTools', 'DXF_LayerTools',
            'DXF_ToSketch', 'DXF_ProfileCheck', 'DXF_ShopTools', 'DXF_Links']
SNAP_BAR = ['Draft_Snap_Lock', 'Draft_Snap_Endpoint', 'Draft_Snap_Midpoint', 'Draft_Snap_Center',
            'Draft_Snap_Intersection', 'Draft_Snap_Perpendicular', 'Draft_Snap_Near', 'Draft_Snap_Ortho',
            'Draft_ToggleGrid']
LINKS = ['DXF_New', 'DXF_DrawOnFace', 'DXF_ImportAsSketch', 'DXF_Holes', None,
         'DXF_EditInDxf', 'DXF_SketchToDxf', None,
         'DXF_PageToDxf', 'DXF_OnPage', 'DXF_RefreshPages', None,
         'DXF_CutFromDxf', 'DXF_SectionToDxf', None,
         'DXF_PatternMaker', 'DXF_CastingWeight', None, 'DXF_OpenWorkbench']

# LibreCAD command line short names
ALIASES = {
    'l': 'Draft_Line', 'li': 'Draft_Line', 'line': 'Draft_Line',
    'pl': 'Draft_Wire', 'pline': 'Draft_Wire', 'polyline': 'Draft_Wire',
    'rec': 'Draft_Rectangle', 'rect': 'Draft_Rectangle', 'rectangle': 'Draft_Rectangle',
    'c': 'Draft_Circle', 'ci': 'Draft_Circle', 'circle': 'Draft_Circle',
    'a': 'Draft_Arc', 'ar': 'Draft_Arc', 'arc': 'Draft_Arc', 'a3': 'Draft_Arc_3Points',
    'el': 'Draft_Ellipse', 'ellipse': 'Draft_Ellipse', 'pg': 'Draft_Polygon', 'polygon': 'Draft_Polygon',
    'sp': 'Draft_BSpline', 'spline': 'Draft_BSpline', 'po': 'Draft_Point', 'point': 'Draft_Point',
    'm': 'Draft_Move', 'mv': 'Draft_Move', 'move': 'Draft_Move', 'co': 'DXF_Copy', 'cp': 'DXF_Copy', 'copy': 'DXF_Copy',
    'ro': 'Draft_Rotate', 'rotate': 'Draft_Rotate', 'sc': 'Draft_Scale', 'scale': 'Draft_Scale',
    'mi': 'Draft_Mirror', 'mirror': 'Draft_Mirror', 'o': 'Draft_Offset', 'of': 'Draft_Offset', 'offset': 'Draft_Offset',
    'tr': 'Draft_Trimex', 'trim': 'Draft_Trimex', 'ex': 'Draft_Trimex', 'extend': 'Draft_Trimex',
    'f': 'Draft_Fillet', 'fi': 'Draft_Fillet', 'fillet': 'Draft_Fillet', 'ch': 'Draft_Fillet', 'chamfer': 'Draft_Fillet',
    'br': 'Draft_Split', 'break': 'Draft_Split', 'j': 'Draft_Join', 'join': 'Draft_Join',
    'x': 'Draft_Downgrade', 'explode': 'Draft_Downgrade', 'st': 'Draft_Stretch', 'stretch': 'Draft_Stretch',
    'e': 'Draft_Edit', 'edit': 'Draft_Edit',
    'd': 'Draft_Dimension', 'dim': 'Draft_Dimension', 't': 'Draft_Text', 'text': 'Draft_Text',
    'le': 'Draft_Label', 'leader': 'Draft_Label', 'h': 'DXF_Hatch', 'hatch': 'DXF_Hatch', 'b': 'DXF_MakeBlock',
    'block': 'DXF_MakeBlock', 'la': 'Draft_LayerManager', 'layer': 'Draft_LayerManager',
    'ts': 'DXF_ToSketch', 'sketch': 'DXF_ToSketch', 'pc': 'DXF_ProfileCheck', 'check': 'DXF_ProfileCheck',
    'pm': 'DXF_PatternMaker', 'pattern': 'DXF_PatternMaker', 'w': 'DXF_CastingWeight', 'weight': 'DXF_CastingWeight',
    'u': 'Std_Undo', 'undo': 'Std_Undo', 're': 'Std_Redo', 'redo': 'Std_Redo', 'z': 'Std_ViewFitAll',
    'zoom': 'Std_ViewFitAll', 'del': 'Std_Delete', 'erase': 'Std_Delete', 's': 'DXF_Save', 'save': 'DXF_Save',
}
_last = ['']


def _icon(name):
    return os.path.join(HERE, name)


def _doc():
    d = App.ActiveDocument
    if d is None:
        raise RuntimeError('open or start a drawing first (New Drawing).')
    return d


def _info(title, msg):
    try:
        import LiteCommon as LC
        LC.info(title, msg)
    except Exception:
        App.Console.PrintMessage('%s: %s\n' % (title, msg))


def _status(msg, ms=6000):
    try:
        Gui.getMainWindow().statusBar().showMessage(msg, ms)
    except Exception:
        pass


def _file_dialog(save, title, start=''):
    from PySide import QtGui
    mw = Gui.getMainWindow()
    f = QtGui.QFileDialog.getSaveFileName if save else QtGui.QFileDialog.getOpenFileName
    p = f(mw, title, start, 'DXF drawing (*.dxf)')
    return p[0] if isinstance(p, tuple) else p


def _sel():
    return Gui.Selection.getSelection()


def _sel_ex():
    return Gui.Selection.getSelectionEx()


def _active_body():
    try:
        b = Gui.ActiveDocument.ActiveView.getActiveObject('pdbody')
        if b is not None:
            return b
    except Exception:
        pass
    for s in _sel():
        try:
            b = s.getParentGeoFeatureGroup()
            if b is not None and b.TypeId == 'PartDesign::Body':
                return b
        except Exception:
            pass
    return None


def _form(title, fields):
    """Small dialog. fields: (label, kind, default, extra). kind: float, choice, bool. Returns list or None."""
    from PySide import QtGui
    dlg = QtGui.QDialog(Gui.getMainWindow())
    dlg.setWindowTitle(title)
    lay = QtGui.QFormLayout(dlg)
    ws = []
    for lab, kind, val, extra in fields:
        if kind == 'float':
            w = QtGui.QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(extra[0], extra[1])
            w.setValue(val)
        elif kind == 'choice':
            w = QtGui.QComboBox()
            w.addItems(extra)
            w.setCurrentIndex(max(0, extra.index(val) if val in extra else 0))
        else:
            w = QtGui.QCheckBox()
            w.setChecked(bool(val))
        lay.addRow(lab, w)
        ws.append((kind, w))
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addRow(bb)
    if not dlg.exec_():
        return None
    out = []
    for kind, w in ws:
        out.append(w.value() if kind == 'float' else (w.currentText() if kind == 'choice' else w.isChecked()))
    return out


# ---------------------------------------------------------------- command classes
class _Cmd:
    def __init__(self, name, text, tip, fn, icon=None, needs_doc=False):
        self.name, self.text, self.tip, self.fn, self.icon, self.needs_doc = name, text, tip, fn, icon, needs_doc

    def GetResources(self):
        r = {'MenuText': self.text, 'ToolTip': self.tip}
        if self.icon:
            r['Pixmap'] = self.icon
        return r

    def IsActive(self):
        return (not self.needs_doc) or App.ActiveDocument is not None

    def Activated(self):
        try:
            self.fn()
        except Exception as e:
            try:
                import LiteCommon as LC
                LC.log('%s: %s' % (self.name, e))
            except Exception:
                pass
            _info(self.text, str(e))


class _Group:
    def __init__(self, text, tip, cmds, icon=None):
        self.text, self.tip, self.cmds, self.icon = text, tip, cmds, icon

    def GetCommands(self):
        have = set(Gui.listCommands())
        return tuple(c for c in self.cmds if c in have)

    def GetDefaultCommand(self):
        return 0

    def GetResources(self):
        r = {'MenuText': self.text, 'ToolTip': self.tip}
        if self.icon:
            r['Pixmap'] = self.icon
        return r

    def IsActive(self):
        return True


# ---------------------------------------------------------------- file
def _new():
    import DxfIO
    import DxfShop
    d = DxfIO.new_drawing()
    DxfShop.shop_layers(d)
    if Gui.activeWorkbench().name() != WB:
        Gui.activateWorkbench(WB)
    _ready()


def _open():
    import DxfIO
    p = _file_dialog(False, 'Open DXF')
    if p:
        DxfIO.open_dxf(p)
        Gui.SendMsgToActiveView('ViewFit')


def _insert():
    import DxfIO
    p = _file_dialog(False, 'Insert DXF into this drawing')
    if p:
        DxfIO.insert_dxf(p, _doc())
        Gui.SendMsgToActiveView('ViewFit')


def _save(as_new=False):
    import DxfIO
    d = _doc()
    p = '' if as_new else getattr(d, 'DxfFile', '')
    if not p:
        p = _file_dialog(True, 'Save DXF', d.Label + '.dxf')
    if p:
        p = DxfIO.save_dxf(d, p)
        _status('Saved %s' % p)


def _copy():
    App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', True)
    Gui.runCommand('Draft_Move')
    _copy_off()


def _copy_off():
    """r30: Copy = Move with copy on. Copy goes off again when it ends, so the next Move moves."""
    if getattr(App, 'activeDraftCommand', None) is not None:
        from PySide import QtCore
        QtCore.QTimer.singleShot(500, _copy_off)
        return False
    App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', False)
    return True


# ---------------------------------------------------------------- sketch / check
def _profile_check(show_ok=True):
    import DxfIO
    import Part
    d = _doc()
    objs = _sel() or DxfIO.drawing_objects(d)
    op, dbl = DxfIO.profile_check(objs)
    old = d.getObject('ProfileCheck')
    if old is not None:
        d.removeObject(old.Name)
    if op or dbl:
        bb = DxfIO._bbox(objs)
        r = max(bb.DiagonalLength / 150.0, 0.3)
        shapes = [Part.makeSphere(r, p) for p in op + dbl]
        m = d.addObject('Part::Feature', 'ProfileCheck')
        m.Shape = Part.Compound(shapes)
        m.Label = 'Profile Check (red = open end or double line)'
        try:
            m.ViewObject.ShapeColor = (1.0, 0.0, 0.0)
        except Exception:
            pass
        d.recompute()
        _info('Profile Check', '%d open ends and %d doubled lines are marked with red dots. Close the gaps '
              '(Trim / Extend, Join) and delete double lines, then check again.' % (len(op), len(dbl)))
        return False
    if show_ok:
        _info('Profile Check', 'Profile is closed. Ready for To Sketch and Pad.')
    return True


def _to_sketch():
    import DxfIO
    d = _doc()
    sel = DxfIO.shapes_only(_sel())
    if not _profile_check(show_ok=False):
        return
    body = _active_body()
    sk = DxfIO.to_sketch(d, sel or None, body=body, live=True)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk)
    _info('To Sketch', 'Made %s (linked: edit the DXF lines and the sketch follows). '
                       'Part Design > Pad or Pocket it.' % sk.Label)


# ---------------------------------------------------------------- Done bar (draw on face / edit sketch)
_session = {}


def _done_bar(show):
    from PySide import QtGui, QtCore
    mw = Gui.getMainWindow()
    bar = mw.findChild(QtGui.QToolBar, 'DxfDoneBar')
    if bar is None and show:
        bar = QtGui.QToolBar('DXF Done', mw)
        bar.setObjectName('DxfDoneBar')
        mw.addToolBar(QtCore.Qt.TopToolBarArea, bar)
        lab = QtGui.QLabel('  Drawing for Part Design: ')
        lab.setObjectName('DxfDoneLabel')
        bar.addWidget(lab)
        a = bar.addAction('Done')
        a.setToolTip('Turn what you drew into the sketch and go back')
        a.triggered.connect(lambda: _cmd_guard('Done', _finish))
        c = bar.addAction('Cancel')
        c.triggered.connect(lambda: _cmd_guard('Cancel', _cancel))
    if bar is not None:
        bar.setVisible(show)
        if show:
            lab = bar.findChild(QtGui.QLabel, 'DxfDoneLabel')
            if lab is not None:
                lab.setText('  %s: draw, then press ' % _session.get('title', 'Drawing'))


def _cmd_guard(title, fn):
    try:
        fn()
    except Exception as e:
        _info(title, str(e))


def _align_plane(shape=None, placement=None):
    try:
        import WorkingPlane
        wp = WorkingPlane.get_working_plane()
        if shape is not None:
            wp.align_to_face(shape)
        elif placement is not None:
            wp.align_to_placement(placement)
        try:
            wp.align_view()
        except Exception:
            pass
    except Exception as e:
        App.Console.PrintLog('DXF plane: %s\n' % e)


def _draw_on_face():
    d = _doc()
    face, owner = None, None
    for s in _sel_ex():
        for sub in s.SubObjects:
            if sub.ShapeType == 'Face':
                face, owner = sub, s.Object
                break
    if face is None:
        raise RuntimeError('pick a flat face of the part first.')
    body = _active_body()
    if body is None and owner is not None:
        try:
            body = owner.getParentGeoFeatureGroup()
        except Exception:
            body = None
    _session.clear()
    _session.update(mode='face', doc=d.Name, body=body.Name if body else '', before=set(o.Name for o in d.Objects),
                    title='Draw on Face')
    Gui.Selection.clearSelection()
    Gui.activateWorkbench(WB)
    _align_plane(shape=face)
    _done_bar(True)
    _status('Draw the profile on the face (type 20,10 or @40<0 in the DXF command line). Then press Done.', 15000)


def _edit_in_dxf():
    import DxfIO
    d = _doc()
    sks = [o for o in _sel() if o.TypeId == 'Sketcher::SketchObject']
    if not sks:
        raise RuntimeError('pick a sketch first.')
    sk = sks[0]
    lk = DxfIO.link_of(sk)
    _session.clear()
    _session.update(doc=d.Name, sketch=sk.Name, title='Edit %s' % sk.Label, before=set(o.Name for o in d.Objects))
    if lk is not None:
        _session.update(mode='linked', objs=[o.Name for o in lk.Sources])
        for o in lk.Sources:
            o.ViewObject.Visibility = True
    else:
        objs = DxfIO.sketch_to_drawing(sk)
        _session.update(mode='edit', objs=[o.Name for o in objs])
    sk.ViewObject.Visibility = False
    Gui.activateWorkbench(WB)
    _align_plane(placement=sk.getGlobalPlacement())
    _done_bar(True)
    _status('Edit with Trim, Offset, Fillet... then press Done (constraints are made again).', 15000)


def _new_objs(d):
    import DxfIO
    return [o for o in DxfIO.drawing_objects(d) if o.Name not in _session.get('before', set())]


def _finish():
    import DxfIO
    if not _session:
        _done_bar(False)
        return
    d = App.getDocument(_session['doc'])
    mode = _session['mode']
    sk = None
    if mode == 'face':
        objs = _new_objs(d)
        if not objs:
            raise RuntimeError('nothing drawn yet. Draw the profile, or press Cancel.')
        body = d.getObject(_session['body']) if _session.get('body') else None
        sk = DxfIO.to_sketch(d, objs, body=body, live=True)
        for o in objs:
            o.ViewObject.Visibility = False
    else:
        sk = d.getObject(_session['sketch'])
        objs = [d.getObject(n) for n in _session.get('objs', []) if d.getObject(n) is not None] + _new_objs(d)
        objs = list(dict.fromkeys(objs))
        if mode == 'linked':
            lk = DxfIO.link_of(sk)
            lk.Sources = DxfIO.shapes_only(objs)
            lk.touch()
            for o in objs:
                o.ViewObject.Visibility = False
        else:
            DxfIO.write_back(sk, DxfIO.shapes_only(objs), remove=True)
        sk.ViewObject.Visibility = True
    d.recompute()
    _session.clear()
    _done_bar(False)
    Gui.activateWorkbench('PartDesignWorkbench')
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk)
    if mode == 'face':
        try:
            Gui.runCommand('PartDesign_Pad')
        except Exception:
            pass


def _cancel():
    if _session:
        d = App.getDocument(_session['doc'])
        if _session.get('mode') == 'edit':
            for n in _session.get('objs', []):
                if d.getObject(n) is not None:
                    d.removeObject(n)
        if _session.get('sketch') and d.getObject(_session['sketch']) is not None:
            d.getObject(_session['sketch']).ViewObject.Visibility = True
        d.recompute()
    _session.clear()
    _done_bar(False)
    Gui.activateWorkbench('PartDesignWorkbench')


# ---------------------------------------------------------------- other links
def _import_as_sketch():
    import DxfIO
    d = App.ActiveDocument or App.newDocument('Part')
    p = _file_dialog(False, 'DXF to sketch')
    if p:
        sk = DxfIO.import_as_sketch(p, d, body=_active_body())
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(sk)
        Gui.SendMsgToActiveView('ViewFit')
        _status('Made %s from %s' % (sk.Label, os.path.basename(p)))


def _holes():
    import DxfShop
    body = _active_body()
    if body is None:
        raise RuntimeError('make the part\'s Body active (double-click it), then pick the circles.')
    objs = _sel()
    if not objs:
        raise RuntimeError('pick the circles drawn on the face (Draw on Face, then circles).')
    v = _form('DXF to Holes', [('Threaded (ISO metric, size from the circle)', 'bool', False, None)])
    if v is None:
        return
    hs = DxfShop.holes(objs, body, threaded=v[0])
    _status('%d hole feature(s) made.' % len(hs))


def _sketch_to_dxf():
    import DxfIO
    sks = [o for o in _sel() if o.TypeId == 'Sketcher::SketchObject']
    if not sks:
        raise RuntimeError('pick a sketch first.')
    p = _file_dialog(True, 'Sketch to DXF', sks[0].Label + '.dxf')
    if p:
        _status('Saved %s' % DxfIO.sketch_to_dxf(sks[0], p))


def _page():
    for o in _sel():
        if o.TypeId == 'TechDraw::DrawPage':
            return o
        for p in getattr(o, 'InList', []):
            if p.TypeId == 'TechDraw::DrawPage':
                return p
    ps = [o for o in _doc().Objects if o.TypeId == 'TechDraw::DrawPage']
    return ps[-1] if ps else None


def _page_to_dxf():
    import DxfIO
    pg = _page()
    if pg is None:
        raise RuntimeError('pick a drawing page first.')
    DxfIO.page_to_dxf(pg)
    import DxfShop
    DxfShop.shop_layers(App.ActiveDocument)
    Gui.activateWorkbench(WB)
    _ready()


def _on_page():
    import DxfIO
    d = _doc()
    objs = DxfIO.shapes_only(_sel()) or [o for o in _sel() if DxfIO._ptype(o) in DxfIO.NOTE_TYPES]
    path = ''
    if not objs and not DxfIO.drawing_objects(d):
        path = _file_dialog(False, 'DXF file to put on the page')
        if not path:
            return
    DxfIO.dxf_on_page(d, objs or None, path or None, _page())
    _status('Drawing placed on the page (stays linked).')


def _refresh_pages():
    import DxfIO
    n = DxfIO.refresh_dxf_on_pages(force=True)
    _status('%d DXF view(s) refreshed.' % n)


def _cut_from_dxf():
    import DxfIO
    sel = _sel()
    solid = [o for o in sel if getattr(o, 'Shape', None) is not None and o.Shape.Solids]
    line = [o for o in DxfIO.shapes_only(sel) if not o.Shape.Solids]
    if not solid or not line:
        raise RuntimeError('pick the part and the cut line drawn in DXF (Ctrl+click both).')
    grp = DxfIO.cut_from_dxf(solid[0], line[0])
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(grp)
    _status('3D Section made along the DXF line. Use the Section bar to turn, hatch or put it on a page.')


def _section_to_dxf():
    import DxfIO
    grp = None
    for o in _sel():
        g = o if hasattr(o, 'LiteBase') else None
        if g is None:
            for p in getattr(o, 'InList', []):
                if hasattr(p, 'LiteBase'):
                    g = p
        if g is not None:
            grp = g
            break
    if grp is None:
        raise RuntimeError('pick a 3D Section (or one of its pieces).')
    p = _file_dialog(True, 'Section face to DXF', grp.Label + '.dxf')
    if p:
        _status('Saved %s' % DxfIO.section_to_dxf(grp, p))


def _pattern_maker():
    import DxfShop
    objs = _sel()
    if not objs:
        raise RuntimeError('pick the finished profile (closed lines) or the finished part.')
    v = _form('Pattern Maker', [
        ('Metal', 'choice', 'Cast iron', DxfShop.MATERIAL_NAMES),
        ('Shrinkage % (0 = usual for the metal)', 'float', 0.0, (0.0, 5.0)),
        ('Machining allowance mm', 'float', 3.0, (0.0, 50.0)),
        ('Draft angle deg (3D block)', 'float', 1.0, (0.0, 15.0)),
        ('Block depth mm (0 = 2D profile only)', 'float', 0.0, (0.0, 5000.0))])
    if v is None:
        return
    mat, sh, al, dr, dp = v
    prof, solid = DxfShop.pattern(objs, _doc(), mat, sh or None, al, dr, dp)
    k = sh or DxfShop.MATERIALS[mat]['shrink']
    _status('Pattern made: +%.1f mm allowance, +%.2f %% shrinkage%s.' % (al, k, ', with %.1f deg draft' % dr if solid else ''))


def _casting_weight():
    import DxfShop
    objs = _sel()
    if not objs:
        raise RuntimeError('pick the part, or a closed profile.')
    solid = any(getattr(o, 'Shape', None) is not None and o.Shape.Solids for o in objs)
    fields = [('Metal', 'choice', 'Cast iron', DxfShop.MATERIAL_NAMES),
              ('Runners and risers %', 'float', 0.0, (0.0, 200.0))]
    if not solid:
        fields += [('Profile is', 'choice', 'Plate (thickness)', ['Plate (thickness)', 'Turned about X', 'Turned about Y']),
                   ('Thickness mm', 'float', 10.0, (0.0, 5000.0))]
    v = _form('Casting Weight', fields)
    if v is None:
        return
    rev, th = None, 0.0
    if not solid:
        rev = None if v[2].startswith('Plate') else v[2][-1]
        th = v[3]
    r = DxfShop.weight(objs, v[0], th, rev, v[1])
    _info('Casting Weight', '%s: %.3f kg  (%.1f cc at %.2f g/cc, %s)%s' % (
        v[0], r['kg'], r['volume_cc'], r['density'], r['how'],
        '\nWith %.0f%% runners and risers: %.3f kg' % (v[1], r['kg_total']) if v[1] else ''))


def _hatch():
    import DxfShop
    objs = _sel()
    if not objs:
        raise RuntimeError('pick a closed profile to hatch.')
    v = _form('Hatch', [('Material', 'choice', 'Cast iron', DxfShop.MATERIAL_NAMES),
                        ('Spacing mm (0 = auto)', 'float', 0.0, (0.0, 100.0)),
                        ('Angle deg', 'float', 45.0, (-180.0, 180.0))])
    if v is not None:
        DxfShop.hatch(objs, _doc(), v[0], v[1], v[2])


def _block():
    import DxfShop
    objs = _sel()
    if not objs:
        raise RuntimeError('pick the objects for the block.')
    DxfShop.make_block(objs, _doc())


def _shop_layers():
    import DxfShop
    DxfShop.shop_layers(_doc())
    _set_layer('Outline')


def _links():
    """Pop-up menu with every DXF link (used on the Lite toolbar in every workbench)."""
    from PySide import QtGui
    m = QtGui.QMenu(Gui.getMainWindow())
    for c in LINKS:
        if c is None:
            m.addSeparator()
            continue
        cmd = _BY_NAME.get(c)
        if cmd is None:
            continue
        a = m.addAction(cmd.text)
        a.setToolTip(cmd.tip)
        a.setEnabled(cmd.IsActive())
        a.triggered.connect(lambda checked=False, n=c: Gui.runCommand(n))
    m.exec_(QtGui.QCursor.pos())


def _open_wb():
    Gui.activateWorkbench(WB)


def _repeat():
    if _last[0]:
        Gui.runCommand(_last[0])


OWN = [
    _Cmd('DXF_New', 'New 2D Drawing', 'New 2D drawing with shop layers, ready to draw', _new, _icon('dxf.svg')),
    _Cmd('DXF_Open', 'Open DXF', 'Open a DXF file as a new drawing', _open),
    _Cmd('DXF_Insert', 'Insert DXF', 'Insert a DXF file into this drawing', _insert, None, True),
    _Cmd('DXF_Save', 'Save DXF', 'Save as DXF (same file again after the first time). Pages showing it update.', _save, None, True),
    _Cmd('DXF_SaveAs', 'Save DXF As', 'Save the drawing as a new DXF file', lambda: _save(True), None, True),
    _Cmd('DXF_Copy', 'Copy', 'Copy objects (Move with copy on)', _copy, None, True),
    _Cmd('DXF_ToSketch', 'To Sketch', 'Chosen objects (or the whole drawing) to a linked Sketcher sketch, '
         'in the active Body. Checks the profile first.', _to_sketch, None, True),
    _Cmd('DXF_ProfileCheck', 'Profile Check', 'Red dots on open ends and double lines (why a Pad fails)',
         _profile_check, None, True),
    _Cmd('DXF_Hatch', 'Hatch', 'Hatch a closed profile: Cast iron, Steel, Bronze, Aluminium', _hatch, None, True),
    _Cmd('DXF_MakeBlock', 'Make Block', 'Group the chosen objects into one block', _block, None, True),
    _Cmd('DXF_ShopLayers', 'Shop Layers', 'Outline, Centre, Hidden, Dimension, Text, Hatch, Pattern', _shop_layers, None, True),
    _Cmd('DXF_PatternMaker', 'Pattern Maker', 'Finished profile or part + machining allowance + shrinkage '
         '(+ draft angle) = pattern', _pattern_maker, None, True),
    _Cmd('DXF_CastingWeight', 'Casting Weight', 'Weight in kg of a part or a closed profile', _casting_weight, None, True),
    _Cmd('DXF_DrawOnFace', 'Draw on Face', 'Pick a part face, draw with DXF tools, Done = sketch + Pad',
         _draw_on_face, None, True),
    _Cmd('DXF_ImportAsSketch', 'DXF to Sketch', 'Open a DXF file as one constrained sketch', _import_as_sketch),
    _Cmd('DXF_Holes', 'DXF to Holes', 'Part Design holes at the picked circles (one feature per size)', _holes, None, True),
    _Cmd('DXF_EditInDxf', 'Edit Sketch in DXF', 'Edit a sketch with Trim, Offset, Fillet..., Done puts it back',
         _edit_in_dxf, None, True),
    _Cmd('DXF_SketchToDxf', 'Sketch to DXF', 'Save a sketch as DXF (laser, plasma, CNC)', _sketch_to_dxf, None, True),
    _Cmd('DXF_PageToDxf', 'Page to DXF (editable)', 'Drawing page to an editable DXF drawing', _page_to_dxf, None, True),
    _Cmd('DXF_OnPage', 'DXF on Page', 'Put the drawing (or a DXF file) on the page, linked', _on_page, None, True),
    _Cmd('DXF_RefreshPages', 'Refresh DXF on Page', 'Read DXF files on pages again', _refresh_pages, None, True),
    _Cmd('DXF_CutFromDxf', 'Cut Line from DXF', '3D Section along a line drawn in DXF (pick part + line)',
         _cut_from_dxf, None, True),
    _Cmd('DXF_SectionToDxf', 'Section to DXF', 'Cut face of a 3D Section with hatch, flat, as DXF', _section_to_dxf, None, True),
    _Cmd('DXF_OpenWorkbench', 'Go to DXF workbench', 'Switch to the DXF workbench', _open_wb),
    _Cmd('DXF_Links', 'DXF Links', 'DXF with Part Design, Sketcher, TechDraw and Section', _links, _icon('dxf.svg')),
    _Cmd('DXF_Repeat', 'Repeat last', 'Run the last DXF command again (Space in the command line)', _repeat),
]
_BY_NAME = dict((c.name, c) for c in OWN)
_registered = []


def register():
    if _registered:
        return
    have = set(Gui.listCommands())
    for c in OWN:
        if c.name not in have:
            Gui.addCommand(c.name, c)
    _registered.append(True)


def _register_groups():
    have = set(Gui.listCommands())
    for name, text, tip, cmds in GROUPS:
        if name not in have:
            Gui.addCommand(name, _Group(text, tip, cmds))


def _draft_init():
    try:
        import Draft_rc  # noqa
    except Exception:
        pass
    for m in ('DraftTools', 'DraftGui'):
        try:
            __import__(m)
        except Exception as e:
            App.Console.PrintWarning('DXF: %s: %s\n' % (m, e))
    try:
        from draftutils import init_tools
        for fn in ('get_draft_drawing_commands', 'get_draft_annotation_commands', 'get_draft_modification_commands',
                   'get_draft_utility_commands_menu', 'get_draft_snap_commands'):
            try:
                getattr(init_tools, fn)()
            except Exception:
                pass
    except Exception:
        pass


def setup(wb):
    _draft_init()
    register()
    _register_groups()
    have = set(Gui.listCommands())
    wb.appendToolbar('DXF', [c for c in MAIN_BAR if c in have])
    wb.appendToolbar('DXF Snap', [c for c in SNAP_BAR if c in have])
    for name, text, tip, cmds in GROUPS:
        wb.appendMenu(['&DXF', text], [c for c in cmds if c in have])
    wb.appendMenu('&DXF', [c for c in ('DXF_ToSketch', 'DXF_ProfileCheck', 'DXF_Repeat') if c in have])
    wb.appendMenu(['&DXF', 'Links'], [c for c in LINKS if c and c in have])
    wb.appendMenu(['&DXF', 'Snaps'], [c for c in SNAP_BAR if c in have])
    try:
        import DxfShop
        DxfShop.apply_styles()
    except Exception:
        pass


# ---------------------------------------------------------------- ready-to-draw + command line
def _set_layer(name):
    try:
        import DxfShop
        d = App.ActiveDocument
        ly = DxfShop.layer_by_name(d, name) if d else None
        if ly is None:
            return
        tb = Gui.draftToolBar
        if hasattr(tb, 'setAutoGroup'):
            tb.setAutoGroup(ly.Name)
        else:
            tb.autogroup = ly.Name
    except Exception:
        pass


def _ready():
    """Top view, XY plane, grid and the usual snaps on. No questions."""
    d = App.ActiveDocument
    if d is None:
        return
    try:
        if not _session:
            import WorkingPlane
            wp = WorkingPlane.get_working_plane()
            wp.set_to_top()
            Gui.activeDocument().activeView().viewTop()
    except Exception:
        pass
    p = App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft')
    p.SetBool('grid', True)
    p.SetBool('alwaysShowGrid', True)
    lite = App.ParamGet('User parameter:BaseApp/Preferences/Mod/Lite')
    if lite.GetInt('DxfSnapsSet', 0) < 1:
        try:
            sn = Gui.Snapper
            want = ('Lock', 'Endpoint', 'Midpoint', 'Center', 'Intersection', 'Perpendicular', 'Near', 'Ortho')
            for i, act in enumerate(getattr(sn, 'toolbarButtons', []) or []):
                nm = act.objectName().replace('SnapButton', '')
                act.setChecked(nm in want)
            if hasattr(sn, 'save_snap_state'):
                sn.save_snap_state()
        except Exception:
            pass
        lite.SetInt('DxfSnapsSet', 1)
    if [o for o in d.Objects if DxfIO_ptype(o) == 'Layer']:
        _set_layer('Outline')


def DxfIO_ptype(o):
    return getattr(getattr(o, 'Proxy', None), 'Type', '') or ''


def _cmdline(show):
    from PySide import QtGui, QtCore
    mw = Gui.getMainWindow()
    bar = mw.findChild(QtGui.QToolBar, 'DxfCommandLine')
    if bar is None and show:
        bar = QtGui.QToolBar('DXF Command Line', mw)
        bar.setObjectName('DxfCommandLine')
        mw.addToolBar(QtCore.Qt.BottomToolBarArea, bar)
        lab = QtGui.QLabel(' Command: ')
        bar.addWidget(lab)
        ed = QtGui.QLineEdit()
        ed.setObjectName('DxfCommandEdit')
        ed.setPlaceholderText('l line, c circle, tr trim, o offset ...  then 20,10  @20,10  @40<30  or a length. '
                              'Space = repeat, Esc = cancel')
        ed.setMinimumWidth(420)
        bar.addWidget(ed)
        hint = QtGui.QLabel('')
        hint.setObjectName('DxfCommandHint')
        bar.addWidget(hint)

        def go():
            t = ed.text()
            ed.clear()
            try:
                hint.setText('  ' + run_text(t))
            except Exception as e:
                hint.setText('  ' + str(e))

        def edited(t):
            if t == ' ':
                ed.clear()
                go()

        ed.returnPressed.connect(go)
        ed.textEdited.connect(edited)
        sc = QtGui.QShortcut(QtGui.QKeySequence('Esc'), ed)
        sc.setContext(QtCore.Qt.WidgetShortcut)
        sc.activated.connect(_escape)
    if bar is not None:
        bar.setVisible(show)
        if show:
            ed = bar.findChild(QtGui.QLineEdit, 'DxfCommandEdit')
            if ed is not None:
                QtCore.QTimer.singleShot(300, ed.setFocus)


def _escape():
    try:
        c = getattr(App, 'activeDraftCommand', None)
        if c is not None:
            c.finish()
            return
    except Exception:
        pass
    try:
        Gui.draftToolBar.escape()
    except Exception:
        pass


def _plane():
    try:
        import WorkingPlane
        wp = WorkingPlane.get_working_plane(update=False)
        return wp.position, wp.u, wp.v
    except Exception:
        return App.Vector(), App.Vector(1, 0, 0), App.Vector(0, 1, 0)


def _last_point(c):
    for a in ('node', 'points'):
        n = getattr(c, a, None)
        if n:
            return n[-1]
    for a in ('center', 'refpoint', 'basepoint', 'origin'):
        p = getattr(c, a, None)
        if p is not None and hasattr(p, 'x'):
            return p
    return None


def run_text(text):
    """LibreCAD command line: a short command name, or a point / length for the running tool."""
    import DxfIO
    t = (text or '').strip()
    if not t:
        if _last[0]:
            Gui.runCommand(_last[0])
            return 'repeat: %s' % _last[0].split('_', 1)[1]
        return 'type a command, e.g. l for line'
    low = t.lower()
    if low in ALIASES:
        n = ALIASES[low]
        Gui.runCommand(n)
        if not n.startswith('Std_'):
            _last[0] = n
        return n.split('_', 1)[1] + ': pick or type the first point'
    c = getattr(App, 'activeDraftCommand', None)
    if c is None:
        raise ValueError('unknown command "%s". Try l, pl, rec, c, a, m, co, ro, o, tr, f, d, t, h, ts' % t)
    last = _last_point(c)
    o, u, v = _plane()
    plain = t.lstrip('@').replace('.', '', 1).replace('-', '', 1).isdigit()
    if plain and hasattr(c, 'numericRadius') and getattr(c, 'center', None) is not None and not t.startswith('@'):
        c.numericRadius(float(t))
        return 'radius %s' % t
    p = DxfIO.parse_point(t, last, o, u, v, getattr(c, 'point', None))
    c.numericInput(p.x, p.y, p.z)
    return 'point %.2f, %.2f' % (p.dot(u) - o.dot(u), p.dot(v) - o.dot(v))


def activated():
    try:
        import WorkingPlane
        WorkingPlane._view_observer_start()
    except Exception:
        pass
    for attr, meth in (('draftToolBar', 'Activated'), ('Snapper', 'show')):
        try:
            getattr(getattr(Gui, attr), meth)()
        except Exception:
            pass
    _ready()
    _cmdline(True)
    if _session:
        _done_bar(True)


def deactivated():
    for attr, meth in (('draftToolBar', 'Deactivated'), ('Snapper', 'hide')):
        try:
            getattr(getattr(Gui, attr), meth)()
        except Exception:
            pass
    try:
        import WorkingPlane
        WorkingPlane._view_observer_stop()
    except Exception:
        pass
    App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', False)
    _cmdline(False)


def context_menu(wb, recipient):
    if recipient == 'View':
        have = set(Gui.listCommands())
        wb.appendContextMenu('', [c for c in ('DXF_Repeat', 'Draft_Move', 'DXF_Copy', 'Draft_Rotate', 'Draft_Offset',
                                              'Draft_Trimex', 'Draft_Downgrade', 'Draft_AddToLayer', 'DXF_ToSketch',
                                              'DXF_ProfileCheck') if c in have])


register()
