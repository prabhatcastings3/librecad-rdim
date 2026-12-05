# -*- coding: utf-8 -*-
# 3D Section by lines (Lite) - Built by A.S.P.
# Draw a chain of lines on the 3D view (with LibreCAD style snaps). The chain becomes a
# cutting wall square to the screen. The part is split into pieces you can move.
# Undo Section brings the full part back. Keep Pieces / Pieces to New File keep them fixed.
import FreeCAD as App
import Part
import LiteCommon as LC

PIECE_COLORS = [(0.95, 0.60, 0.15), (0.35, 0.60, 0.90), (0.45, 0.78, 0.45),
                (0.85, 0.40, 0.45), (0.70, 0.55, 0.85), (0.90, 0.85, 0.35)]


# ---------------------------------------------------------------- geometry (no GUI)
def wall_shape(pts, d, L):
    """Polyline pts (3D) swept along view direction d: a stepped wall that runs past the part."""
    d = App.Vector(d)
    d.normalize()
    p = [App.Vector(x) for x in pts]
    c = p[0]
    p = [q - d * ((q - c).dot(d)) for q in p]  # flat on one plane square to the view
    clean = [p[0]]
    for q in p[1:]:
        if (q - clean[-1]).Length > 1e-6:
            clean.append(q)
    if len(clean) < 2:
        raise RuntimeError('draw at least one line (2 points).')
    a = clean[0] - clean[1]
    a.normalize()
    b = clean[-1] - clean[-2]
    b.normalize()
    clean[0] = clean[0] + a * L
    clean[-1] = clean[-1] + b * L
    w = Part.makePolygon([q - d * L for q in clean])
    return w.extrude(d * (2 * L))


def tangent_points(P, C, r, N):
    """Points on circle (centre C, radius r, axis N) where a line from P just touches it."""
    import math
    N = App.Vector(N)
    N.normalize()
    Pp = P - N * ((P - C).dot(N))
    w = Pp - C
    dd = w.Length
    if dd <= r + 1e-9:
        return []
    w.normalize()
    t = N.cross(w)
    a = math.acos(r / dd)
    return [C + (w * math.cos(a) + t * math.sin(a)) * r,
            C + (w * math.cos(a) - t * math.sin(a)) * r]


def _base_of(obj):
    try:
        body = obj.getParentGeoFeatureGroup()
        if body is not None and body.TypeId == 'PartDesign::Body':
            return body
    except Exception:
        pass
    return obj


def make(obj, pts, d, name=None):
    """Split obj with the wall. Returns the section group (holds wall, split, pieces)."""
    import BOPTools.SplitFeatures as SF
    doc = obj.Document
    if name is None:
        k = 1
        while doc.getObject('LineSection%03d' % k):
            k += 1
        name = 'LineSection%03d' % k
    L = obj.Shape.BoundBox.DiagonalLength * 2 + 10
    grp = doc.addObject('App::DocumentObjectGroup', name)
    grp.Label = '3D Section ' + name[-3:]
    grp.addProperty('App::PropertyLink', 'LiteBase', 'Lite', 'part that was cut')
    grp.addProperty('App::PropertyVector', 'LiteDir', 'Lite', 'view direction')
    grp.LiteBase = obj
    grp.LiteDir = App.Vector(d)
    grp.addProperty('App::PropertyVectorList', 'LitePts', 'Lite', 'drawn points')
    grp.LitePts = [App.Vector(q) for q in pts]
    wall = doc.addObject('Part::Feature', name + '_Wall')
    wall.Shape = wall_shape(pts, d, L)
    sl = SF.makeSlice(name + '_Split')
    sl.Base = obj
    sl.Tools = [wall]
    sl.Mode = 'Split'
    doc.recompute()
    solids = sl.Shape.Solids if not sl.Shape.isNull() else []
    if len(solids) < 2:
        for o in (sl, wall, grp):
            doc.removeObject(o.Name)
        raise RuntimeError('the lines do not cut the part. Draw them across the part.')
    grp.addObject(wall)
    grp.addObject(sl)
    pieces = []
    for i in range(len(solids)):
        f = doc.addObject('Part::FeaturePython', '%s_Piece%d' % (name, i + 1))
        _PieceSrc(f, sl, i)
        if App.GuiUp:
            try:
                f.ViewObject.Proxy = 0
            except Exception:
                pass
        f.Label = 'Piece %d' % (i + 1)
        grp.addObject(f)
        pieces.append(f)
    doc.recompute()
    if App.GuiUp:
        for o in (wall, sl):
            o.ViewObject.Visibility = False
        obj.ViewObject.Visibility = False
        try:
            grp.ViewObject.Visibility = True
        except Exception:
            pass
        for i, f in enumerate(pieces):
            f.ViewObject.Visibility = True
            try:
                f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
            except Exception:
                pass
    LC.log('3D Section by lines: %s cut in %d pieces' % (obj.Label, len(pieces)))
    return grp


class _PieceSrc:
    """One solid of the split, linked: updates when the part changes."""
    def __init__(self, fp, split, idx):
        fp.addProperty('App::PropertyLink', 'Split', 'Lite', 'split result')
        fp.addProperty('App::PropertyInteger', 'Index', 'Lite', 'piece number')
        fp.Split = split
        fp.Index = idx
        fp.Proxy = self

    def execute(self, fp):
        s = fp.Split.Shape.Solids if fp.Split and not fp.Split.Shape.isNull() else []
        if fp.Index < len(s):
            pl = fp.Placement  # keep where the user moved the piece
            fp.Shape = s[fp.Index].copy()
            fp.Placement = pl

    def dumps(self):
        return None

    def loads(self, state):
        return None


def sections(doc):
    return [o for o in doc.Objects if o.TypeId == 'App::DocumentObjectGroup' and hasattr(o, 'LiteBase')]


def pieces(grp):
    return [o for o in grp.Group if hasattr(o, 'Index') and hasattr(o, 'Split')]


def piece_shape(f):
    return f.Shape.copy()


def spread(grp, gap=None):
    """Move the pieces apart, square to the view, so you can see inside."""
    d = App.Vector(grp.LiteDir)
    d.normalize()
    ps = pieces(grp)
    if not ps:
        return
    allc = App.Vector()
    cs = []
    for lk in ps:
        c = lk.Shape.BoundBox.Center - lk.Placement.Base
        cs.append(c)
        allc = allc + c
    allc = allc * (1.0 / len(ps))
    if gap is None:
        gap = grp.LiteBase.Shape.BoundBox.DiagonalLength * 0.3
    for lk, c in zip(ps, cs):
        v = c - allc
        v = v - d * v.dot(d)
        if v.Length < 1e-6:
            continue
        v.normalize()
        lk.Placement = App.Placement(v * gap, App.Rotation())
    grp.Document.recompute()


def undo(grp):
    """Remove the section: pieces, wall and split go, the full part shows again."""
    doc = grp.Document
    base = grp.LiteBase
    names = [o.Name for o in grp.Group]
    names.reverse()
    for n in names:
        if doc.getObject(n):
            doc.removeObject(n)
    doc.removeObject(grp.Name)
    if base is not None and App.GuiUp:
        base.ViewObject.Visibility = True
    doc.recompute()


def keep(grp):
    """Fixed copies of the pieces (where you moved them). Linked section removed. Part stays, hidden."""
    doc = grp.Document
    out = doc.addObject('App::DocumentObjectGroup', 'KeptPieces')
    out.Label = 'Kept pieces (%s)' % grp.LiteBase.Label
    made = []
    for i, lk in enumerate(pieces(grp)):
        f = doc.addObject('Part::Feature', 'KeptPiece')
        f.Shape = piece_shape(lk)
        f.Label = 'Kept piece %d' % (i + 1)
        out.addObject(f)
        made.append(f)
    base = grp.LiteBase
    undo(grp)
    if App.GuiUp:
        base.ViewObject.Visibility = False
        for i, f in enumerate(made):
            f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
    doc.recompute()
    return out


def to_new_file(grp, path=None):
    """Pieces (where you moved them) as fixed parts in a new file. This file is not changed."""
    src = grp.Document
    nd = App.newDocument('Pieces')
    for i, lk in enumerate(pieces(grp)):
        f = nd.addObject('Part::Feature', 'Piece%d' % (i + 1))
        f.Shape = piece_shape(lk)
        f.Label = 'Piece %d' % (i + 1)
    nd.recompute()
    if App.GuiUp:
        for i, f in enumerate(nd.Objects):
            try:
                f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
            except Exception:
                pass
    if path:
        nd.saveAs(path)
    try:
        App.setActiveDocument(src.Name) if not App.GuiUp else None
    except Exception:
        pass
    return nd


# ---------------------------------------------------------------- GUI: snap bar + drawing
SNAPS = [('Free', 'No snap: point where you click', False),
         ('End', 'Endpoint / corner', True),
         ('Mid', 'Middle of an edge', True),
         ('Center', 'Centre of a circle or arc', True),
         ('Intersection', 'Where two edges cross', True),
         ('On Edge', 'Nearest point on an edge', True),
         ('Tangent', 'Line from the last point just touching a circle or arc', True),
         ('Grid', 'Grid points (size next to it)', False),
         ('Ortho', 'Straight across / up lines. Other snaps still work: the line stops level with the snapped point', False)]

_bar = {}
_active = [None]


def _mw():
    import FreeCADGui as Gui
    return Gui.getMainWindow()


def _current_section():
    import FreeCADGui as Gui
    doc = App.ActiveDocument
    if doc is None:
        return None
    for s in Gui.Selection.getSelection():
        for g in sections(doc):
            if s in g.Group or s == g:
                return g
    secs = sections(doc)
    return secs[-1] if secs else None


def _sec_action(fn):
    def run():
        try:
            g = _current_section()
            if g is None:
                LC.info('3D Section', 'No 3D Section in this file yet.')
                return
            fn(g)
        except Exception as e:
            LC.fail('3D Section', e)
    return run


def _do_move(g):
    import FreeCADGui as Gui
    sel = [s for s in Gui.Selection.getSelection() if s in pieces(g)]
    if not sel:
        LC.info('Move Piece', 'Click one piece in the 3D view (or tree) first, then press Move Piece.\n'
                'Drag the arrows to move it, the rings to turn it. Click OK in the panel when done.')
        return
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sel[0])
    Gui.runCommand('Std_TransformManip')


def _do_edit(g):
    if not hasattr(g, 'LitePts') or len(g.LitePts) < 2:
        LC.info('Edit Lines', 'This cut has no saved lines (made with an older version).')
        return
    if _active[0] is not None:
        _active[0].cancel()
    Drawer(g.LiteBase, pts=list(g.LitePts), d=App.Vector(g.LiteDir), replace=g)


def _do_spread(g):
    g.Document.openTransaction('Spread pieces')
    spread(g)
    g.Document.commitTransaction()


def _do_undo(g):
    g.Document.openTransaction('Undo Section')
    undo(g)
    g.Document.commitTransaction()


def _do_keep(g):
    g.Document.openTransaction('Keep Pieces')
    keep(g)
    g.Document.commitTransaction()
    LC.info('Keep Pieces', 'Pieces kept as fixed parts in the tree (group "Kept pieces").\nYour original part is hidden, not changed.')


def _do_newfile(g):
    from PySide import QtGui
    import os
    start = g.Document.FileName or os.path.join(os.path.expanduser('~'), 'Pieces.FCStd')
    start = os.path.join(os.path.dirname(start), (g.Document.Label or 'Part') + '_pieces.FCStd')
    path, _f = QtGui.QFileDialog.getSaveFileName(_mw(), 'Save pieces to new file', start, 'FreeCAD file (*.FCStd)')
    if not path:
        return
    if not path.lower().endswith('.fcstd'):
        path += '.FCStd'
    to_new_file(g, path)
    LC.info('Pieces to New File', 'Saved:\n%s\n\nIt is open in a new tab.' % path)


def snap_bar():
    """The Section bar: snaps, drawing buttons and piece buttons. Built once."""
    from PySide import QtGui, QtCore
    if _bar.get('tb') is not None:
        return _bar['tb']
    mw = _mw()
    tb = QtGui.QToolBar('Lite 3D Section', mw)
    tb.setObjectName('LiteSectionBar')
    tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
    mw.addToolBarBreak(QtCore.Qt.TopToolBarArea)
    mw.addToolBar(QtCore.Qt.TopToolBarArea, tb)
    try:
        mw.insertToolBarBreak(tb)
    except Exception:
        pass
    tb.addWidget(QtGui.QLabel(' Snap: '))
    acts = {}
    for name, tip, on in SNAPS:
        a = tb.addAction(name)
        a.setCheckable(True)
        a.setChecked(on)
        a.setToolTip(tip)
        acts[name] = a

    def free_toggled(chk):
        if chk:
            for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent', 'Grid'):
                acts[n].setChecked(False)
    acts['Free'].toggled.connect(free_toggled)
    for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent', 'Grid'):
        acts[n].toggled.connect(lambda chk: chk and acts['Free'].setChecked(False))
    grid = QtGui.QDoubleSpinBox()
    grid.setRange(0.1, 1000)
    grid.setValue(5.0)
    grid.setSuffix(' mm')
    grid.setToolTip('Grid size')
    tb.addWidget(grid)
    tb.addSeparator()
    ins = tb.addAction('Insert')
    ins.setCheckable(True)
    ins.setToolTip('Click a drawn line to add a corner on it, then click where that corner goes')
    acts['Insert'] = ins
    for txt, tip, key in (('Back', 'Remove the last point (Backspace)', 'back'),
                          ('Finish', 'Cut with the lines (right-click or Enter)', 'finish'),
                          ('Cancel', 'Stop drawing (Esc)', 'cancel')):
        a = tb.addAction(txt)
        a.setToolTip(tip)
        a.triggered.connect(lambda checked=False, k=key: _active[0] and getattr(_active[0], k)())
    tb.addSeparator()
    for txt, tip, fn in (('Edit Lines', 'Open the lines of this cut again (add / insert corners), Finish re-cuts', _do_edit),
                         ('Move Piece', 'Click a piece, then this: drag it anywhere', _do_move),
                         ('Spread', 'Move the pieces apart to see inside', _do_spread),
                         ('Undo Section', 'Remove the cut, show the full part again', _do_undo),
                         ('Keep Pieces', 'Keep the pieces as fixed parts in this file', _do_keep),
                         ('Pieces to New File', 'Save the pieces in a new FreeCAD file', _do_newfile)):
        a = tb.addAction(txt)
        a.setToolTip(tip)
        a.triggered.connect(_sec_action(fn))
    cl = tb.addAction('Close bar')
    cl.triggered.connect(tb.hide)
    _bar.update(tb=tb, acts=acts, grid=grid)
    return tb


class Drawer:
    PIX = 15  # snap radius on screen

    def __init__(self, obj, pts=None, d=None, replace=None):
        import FreeCADGui as Gui
        from pivy import coin
        self.coin = coin
        self.obj = obj
        self.doc = obj.Document
        self.view = Gui.ActiveDocument.ActiveView
        if not hasattr(self.view, 'getViewDirection'):
            raise RuntimeError('click on the 3D tab first, then press 3D Section.')
        d = App.Vector(d) if d is not None else App.Vector(self.view.getViewDirection())
        d.normalize()
        self.replace = replace
        self.ins_idx = None
        self.d = d
        self.c = obj.Shape.BoundBox.Center
        rot = self.view.getCameraOrientation()
        self.u = rot.multVec(App.Vector(1, 0, 0))
        self.v = rot.multVec(App.Vector(0, 1, 0))
        self.pts = [App.Vector(q) for q in (pts or [])]
        self.cur = None
        self.shape = Part.getShape(obj)
        self._edges = self.shape.Edges
        self._build_preview()
        self.cbs = [
            (coin.SoLocation2Event.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoLocation2Event.getClassTypeId(), self.on_move)),
            (coin.SoMouseButtonEvent.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoMouseButtonEvent.getClassTypeId(), self.on_click)),
            (coin.SoKeyboardEvent.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoKeyboardEvent.getClassTypeId(), self.on_key))]
        snap_bar().show()
        _active[0] = self
        try:
            Gui.getMainWindow().statusBar().showMessage(
                '3D Section: click points on the part (snaps on the Section bar). Right-click / Enter = cut, Backspace = back, Esc = cancel.')
        except Exception:
            pass

    # preview in the 3D view (drawn on top)
    def _build_preview(self):
        coin = self.coin
        self.root = coin.SoAnnotation()
        st = coin.SoDrawStyle()
        st.lineWidth = 3
        st.pointSize = 9
        col = coin.SoBaseColor()
        col.rgb = (1.0, 0.5, 0.0)
        self.coords = coin.SoCoordinate3()
        self.lines = coin.SoLineSet()
        self.mcol = coin.SoBaseColor()
        self.mcol.rgb = (0.1, 1.0, 0.2)
        self.mco = coin.SoCoordinate3()
        self.mk = coin.SoMarkerSet()
        try:
            self.mk.markerIndex = coin.SoMarkerSet.CIRCLE_LINE_9_9
        except Exception:
            pass
        for n in (st, col, self.coords, self.lines):
            self.root.addChild(n)
        msep = coin.SoSeparator()
        for n in (self.mcol, self.mco, self.mk):
            msep.addChild(n)
        self.root.addChild(msep)
        gsep = coin.SoSeparator()
        gst = coin.SoDrawStyle()
        gst.lineWidth = 1
        gst.linePattern = 0xF0F0
        gcol = coin.SoBaseColor()
        gcol.rgb = (0.1, 1.0, 0.2)
        self.gco = coin.SoCoordinate3()
        self.gls = coin.SoLineSet()
        for n in (gst, gcol, self.gco, self.gls):
            gsep.addChild(n)
        self.root.addChild(gsep)
        self.guide = None
        self.view.getSceneGraph().addChild(self.root)
        self._refresh()

    def _refresh(self):
        g = getattr(self, 'guide', None)
        if g and hasattr(self, 'gco'):
            self.gco.point.setValues(0, 2, [(q.x, q.y, q.z) for q in g])
            self.gco.point.setNum(2)
            self.gls.numVertices.setValue(2)
        elif hasattr(self, 'gco'):
            self.gco.point.setNum(0)
            self.gls.numVertices.setValue(0)
        p = list(self.pts) + ([self.cur] if self.cur is not None and self.ins_idx is None else [])
        self.coords.point.setValues(0, len(p), [(q.x, q.y, q.z) for q in p])
        self.coords.point.setNum(len(p))
        self.lines.numVertices.setValue(len(p) if len(p) >= 2 else 0)
        if self.cur is not None:
            self.mco.point.setValues(0, 1, [(self.cur.x, self.cur.y, self.cur.z)])
            self.mco.point.setNum(1)
        else:
            self.mco.point.setNum(0)

    def _flat(self, q):
        return q - self.d * ((q - self.c).dot(self.d))

    def _scr(self, q):
        try:
            s = self.view.getPointOnScreen(q)
            return App.Vector(s[0], s[1], 0)
        except Exception:
            return None

    def _cands(self, info, pick):
        acts = _bar['acts']
        on = lambda n: acts[n].isChecked() and not acts['Free'].isChecked()
        out = []
        sub = None
        try:
            obj = self.doc.getObject(info.get('ParentObject') or info['Object'])
            name = info.get('SubName') if info.get('ParentObject') else info.get('Component')
            sub = Part.getShape(obj, name or '', needSubElement=True)
        except Exception:
            try:
                sub = self.doc.getObject(info['Object']).Shape.getElement(info['Component'])
            except Exception:
                sub = None
        edges = []
        if sub is not None and not sub.isNull():
            if sub.ShapeType == 'Vertex':
                if on('End'):
                    out.append(sub.Point)
            else:
                edges = sub.Edges
        for e in edges:
            if on('End'):
                out += [v.Point for v in e.Vertexes]
            if on('Mid'):
                try:
                    out.append(e.valueAt((e.FirstParameter + e.LastParameter) / 2.0))
                except Exception:
                    pass
            if on('Center') and hasattr(e.Curve, 'Center'):
                out.append(App.Vector(e.Curve.Center))
        if on('End'):
            out += list(self.pts)
        best = self._nearest(out, pick)
        if best is None and on('Tangent') and self.pts:
            P = self.pts[-1] if self.ins_idx is None else self.pts[self.ins_idx - 1]
            tp = []
            for e in edges:
                c = e.Curve
                if hasattr(c, 'Center') and hasattr(c, 'Radius'):
                    for q in tangent_points(P, App.Vector(c.Center), c.Radius, App.Vector(c.Axis)):
                        try:
                            if e.distToShape(Part.Vertex(q))[0] < 1e-4:
                                tp.append(q)
                        except Exception:
                            tp.append(q)
            old = self.PIX
            self.PIX = 40
            best = self._nearest(tp, pick)
            self.PIX = old
        if best is None and edges and sub.ShapeType == 'Edge':
            e = edges[0]
            if on('Intersection'):
                ip = []
                bb = e.BoundBox
                bb.enlarge(1e-3)
                for o in self._edges:
                    if o.BoundBox.intersect(bb) and not o.isSame(e):
                        try:
                            ip += [v.Point for v in e.section(o).Vertexes]
                        except Exception:
                            pass
                best = self._nearest(ip, pick)
            if best is None and on('On Edge'):
                try:
                    best = e.distToShape(Part.Vertex(pick))[1][0][0]
                except Exception:
                    pass
        return best

    def _nearest(self, pts, pick_scr):
        best, bd = None, self.PIX
        for q in pts:
            s = self._scr(q)
            if s is None:
                continue
            dd = (s - pick_scr).Length
            if dd < bd:
                best, bd = q, dd
        return best

    def snap(self, x, y):
        acts = _bar['acts']
        raw = self._flat(App.Vector(self.view.getPoint(x, y)))
        q = None
        info = None
        try:
            info = self.view.getObjectInfo((x, y))
        except Exception:
            info = None
        scr = App.Vector(x, y, 0)
        if info and not acts['Free'].isChecked():
            try:
                hit = App.Vector(info['x'], info['y'], info['z'])
            except Exception:
                hit = raw
            q = self._cands(info, scr)
            if q is None and acts['On Edge'].isChecked() and 'Edge' in str(info.get('Component', '')):
                q = hit
        elif not acts['Free'].isChecked() and acts['End'].isChecked():
            q = self._nearest(list(self.pts), scr)
        snapped = q is not None
        if q is None:
            q = raw
            if acts['Grid'].isChecked():
                g = _bar['grid'].value()
                a = round((q - self.c).dot(self.u) / g) * g
                b = round((q - self.c).dot(self.v) / g) * g
                q = self.c + self.u * a + self.v * b
        q = self._flat(q)
        self.guide = None
        if acts['Ortho'].isChecked() and self.pts:
            p0 = self.pts[-1] if self.ins_idx is None else self.pts[self.ins_idx - 1]
            dr = raw - p0
            # direction (across / up) follows the mouse, not the snapped point,
            # so a snap off the line only sets how far the straight line goes
            if not snapped or getattr(self, 'axis', None) is None:
                self.axis = 'u' if abs(dr.dot(self.u)) >= abs(dr.dot(self.v)) else 'v'
            ax = self.u if self.axis == 'u' else self.v
            q2 = p0 + ax * (q - p0).dot(ax)
            if snapped and (q2 - q).Length > 1e-6:
                self.guide = (q, q2)  # dashed helper line from the snap to the stop point
            q = q2
        return q

    def on_move(self, cb):
        try:
            pos = cb.getEvent().getPosition()
            self.cur = self.snap(pos[0], pos[1])
            if self.ins_idx is not None:
                self.pts[self.ins_idx] = self.cur
            self._refresh()
        except Exception as e:
            LC.log('3D Section move: %s' % e)

    def on_click(self, cb):
        ev = cb.getEvent()
        coin = self.coin
        if ev.getState() != coin.SoMouseButtonEvent.DOWN:
            return
        b = ev.getButton()
        if b == coin.SoMouseButtonEvent.BUTTON1:
            pos = ev.getPosition()
            try:
                q = self.snap(pos[0], pos[1])
                if self.ins_idx is not None:
                    self.pts[self.ins_idx] = q
                    self.ins_idx = None
                elif _bar['acts']['Insert'].isChecked() and len(self.pts) >= 2:
                    i = self._seg_at(pos[0], pos[1])
                    if i is not None:
                        self.pts.insert(i + 1, q)
                        self.ins_idx = i + 1
                else:
                    self.pts.append(q)
                self._refresh()
            except Exception as e:
                LC.log('3D Section click: %s' % e)
            cb.setHandled()
        elif b == coin.SoMouseButtonEvent.BUTTON2:
            cb.setHandled()
            from PySide import QtCore
            QtCore.QTimer.singleShot(0, self.finish)

    def on_key(self, cb):
        ev = cb.getEvent()
        coin = self.coin
        if ev.getState() != coin.SoButtonEvent.DOWN:
            return
        k = ev.getKey()
        from PySide import QtCore
        if k == coin.SoKeyboardEvent.ESCAPE:
            cb.setHandled()
            QtCore.QTimer.singleShot(0, self.cancel)
        elif k in (coin.SoKeyboardEvent.RETURN, coin.SoKeyboardEvent.ENTER):
            cb.setHandled()
            QtCore.QTimer.singleShot(0, self.finish)
        elif k == coin.SoKeyboardEvent.BACKSPACE:
            cb.setHandled()
            self.back()

    def _seg_at(self, x, y):
        m = App.Vector(x, y, 0)
        best, bd = None, self.PIX
        for i in range(len(self.pts) - 1):
            a, b = self._scr(self.pts[i]), self._scr(self.pts[i + 1])
            if a is None or b is None:
                continue
            ab = b - a
            L2 = ab.dot(ab)
            t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, (m - a).dot(ab) / L2))
            dd = (a + ab * t - m).Length
            if dd < bd:
                best, bd = i, dd
        return best

    def back(self):
        if self.ins_idx is not None:
            self.pts.pop(self.ins_idx)
            self.ins_idx = None
            self._refresh()
            return
        if self.pts:
            self.pts.pop()
            self._refresh()

    def _stop(self):
        for t, h in self.cbs:
            try:
                self.view.removeEventCallbackPivy(t, h)
            except Exception:
                pass
        self.cbs = []
        try:
            self.view.getSceneGraph().removeChild(self.root)
        except Exception:
            pass
        _active[0] = None
        try:
            _mw().statusBar().clearMessage()
        except Exception:
            pass

    def cancel(self):
        self._stop()

    def finish(self):
        if _active[0] is not self:
            return
        if len(self.pts) < 2:
            LC.info('3D Section', 'Click at least 2 points across the part, then right-click or Finish.')
            return
        pts = list(self.pts)
        self._stop()
        try:
            self.doc.openTransaction('3D Section by lines')
            try:
                if self.replace is not None and self.doc.getObject(self.replace.Name):
                    undo(self.replace)
                g = make(self.obj, pts, self.d)
            finally:
                self.doc.commitTransaction()
            try:
                import FreeCADGui as Gui
                for o in g.Group:
                    if hasattr(o, 'Index'):
                        o.ViewObject.show()
                Gui.SendMsgToActiveView('ViewFit')
            except Exception:
                pass
            LC.info('3D Section', 'Done. On the Section bar: Move Piece, Spread, Undo Section, Keep Pieces, Pieces to New File.')
        except Exception as e:
            LC.fail('3D Section', e)


def start(obj):
    if _active[0] is not None:
        _active[0].cancel()
    Drawer(_base_of(obj))
