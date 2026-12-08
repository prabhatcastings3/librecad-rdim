# -*- coding: utf-8 -*-
# Shape Maker - Built by A.S.P.
# Simple steps for complex 3D parts:
#   1. Turned Profile  - half profile + axis -> turned solid, cut / add / keep common with a block or part
#   2. Taper Face      - pick faces, type an angle (draft from a base face)
#   3. Curve Blend     - pick two faces (or edges), they are joined with a round
#   4. Profile Loft    - start shape + end shape (+ more) -> solid between them
#   (5. 2 or 3 Views to 3D lives in TwoViewTo3D.py)
# Every tool keeps its values editable in the tree and shows a live preview before OK.
import math
import FreeCAD as App
from FreeCAD import Vector
import Part
import LiteCommon as LC

try:
    import FreeCADGui as Gui
except Exception:  # freecadcmd
    Gui = None

AXES = {'X axis': Vector(1, 0, 0), 'Y axis': Vector(0, 1, 0), 'Z axis': Vector(0, 0, 1)}
MODES = ('Cut from it', 'Add to it', 'Keep only common part')


class UserError(Exception):
    """A plain message for the user (no traceback)."""


# ---------------------------------------------------------------- helpers
def _shape(o):
    try:
        return o.Shape
    except Exception:
        return None


def _is_solid(o):
    s = _shape(o)
    try:
        return s is not None and not s.isNull() and len(s.Solids) > 0
    except Exception:
        return False


def _is_profile(o):
    s = _shape(o)
    try:
        return s is not None and not s.isNull() and s.Edges and not s.Solids
    except Exception:
        return False


def _closed_wires(o):
    s = _shape(o)
    ws = [w for w in s.Wires if w.isClosed()]
    if not ws:
        try:
            ws = [w for w in (Part.Wire(e) for e in Part.__sortEdges__(s.Edges)) if w.isClosed()]
        except Exception:
            ws = []
        if not ws:
            try:
                w = Part.Wire(Part.__sortEdges__(s.Edges))
                if w.isClosed():
                    ws = [w]
            except Exception:
                pass
    return ws


def _line_of(edge):
    try:
        if isinstance(edge.Curve, (Part.Line, Part.LineSegment)) or 'Line' in edge.Curve.TypeId:
            p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
            if (p1 - p0).Length > 1e-6:
                return p0, (p1 - p0).normalize()
    except Exception:
        pass
    return None


def longest_line(shape):
    best = None
    for e in shape.Edges:
        ln = _line_of(e)
        if ln and (best is None or e.Length > best[0]):
            best = (e.Length, ln)
    return best[1] if best else None


def body_of(o):
    """(body, base feature) for a PartDesign object, else (None, None)."""
    if o is None:
        return None, None
    if o.TypeId == 'PartDesign::Body':
        return o, o.Tip
    try:
        b = o.getParentGeoFeatureGroup()
        if b is not None and b.TypeId == 'PartDesign::Body':
            return b, b.Tip
    except Exception:
        pass
    return None, None


def _faces_like(src, names, dst):
    """Same faces of src (by name) found again in dst by area + centre."""
    out = []
    for n in names:
        f = src.getElement(n)
        best = None
        for i, g in enumerate(dst.Faces):
            if abs(g.Area - f.Area) > 1e-3 * max(1.0, f.Area):
                continue
            d = (g.CenterOfMass - f.CenterOfMass).Length
            if best is None or d < best[0]:
                best = (d, 'Face%d' % (i + 1))
        if best is None or best[0] > 1e-3:
            raise UserError('Face %s was not found on the last feature of the Body. Select it again on the part.' % n)
        out.append(best[1])
    return out


def _edges_like(src, names, dst):
    out = []
    for n in names:
        e = src.getElement(n)
        best = None
        for i, g in enumerate(dst.Edges):
            if abs(g.Length - e.Length) > 1e-3 * max(1.0, e.Length):
                continue
            d = (g.CenterOfMass - e.CenterOfMass).Length
            if best is None or d < best[0]:
                best = (d, 'Edge%d' % (i + 1))
        if best is None or best[0] > 1e-3:
            raise UserError('Edge %s was not found on the last feature of the Body.' % n)
        out.append(best[1])
    return out


def ensure_body(doc, o, made):
    """Body and its last feature for o. A plain part gets a new Body with o as its base."""
    b, tip = body_of(o)
    if b is not None:
        return b, tip
    b = doc.addObject('PartDesign::Body', 'Body')
    made.append(b)
    b.BaseFeature = o
    doc.recompute()
    return b, o


def hide(o):
    try:
        o.ViewObject.Visibility = False
    except Exception:
        pass


def show(o):
    try:
        o.ViewObject.Visibility = True
    except Exception:
        pass


def _check(feat, what):
    try:
        bad = 'Invalid' in feat.State or 'Error' in feat.State
    except Exception:
        bad = False
    s = _shape(feat)
    if bad or s is None or s.isNull() or not s.isValid() or not s.Solids:
        raise UserError('%s could not be made with these values.' % what)


def _boolean(doc, mode, base, tool, made, name):
    t = {'Cut from it': 'Part::Cut', 'Add to it': 'Part::Fuse', 'Keep only common part': 'Part::Common'}[mode]
    r = doc.addObject(t, name)
    made.append(r)
    r.Base = base
    r.Tool = tool
    try:
        r.Refine = True
    except Exception:
        pass
    return r


def _frame(axis):
    """Placement whose X runs along axis and Z points up as much as possible."""
    x = Vector(axis).normalize()
    up = Vector(0, 0, 1) if abs(x.z) < 0.9 else Vector(0, 1, 0)
    z = up - x * up.dot(x)
    z.normalize()
    y = z.cross(x)
    m = App.Matrix(x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, 0, 0, 0, 1)
    return App.Placement(m).Rotation


def make_body(doc, feat, made):
    b = doc.addObject('PartDesign::Body', 'Body')
    made.append(b)
    b.BaseFeature = feat
    hide(feat)
    return b


# ---------------------------------------------------------------- 1. Turned profile
def turned(doc, profile, axis='Longest straight edge', axis_obj=None, angle=360.0,
           target=None, mode='Add to it', width=0.0, below=0.0, above=0.0, body=False, made=None):
    """Revolve a half profile around an axis; combine with target or a new block.
    Returns (final feature, report lines)."""
    made = [] if made is None else made
    if profile is None or not _is_profile(profile):
        raise UserError('Select a closed half profile (sketch or DXF lines) first.')
    if not _closed_wires(profile):
        raise UserError('The profile is not closed. Run Profile Check to find the gap.')
    ps = profile.Shape
    if axis == 'Selected line':
        if axis_obj is None:
            raise UserError('Select the axis line together with the profile, or choose another axis.')
        ln = longest_line(axis_obj.Shape)
        if ln is None:
            raise UserError('The axis must be a straight line.')
    elif axis in AXES:
        ln = (Vector(0, 0, 0), AXES[axis])
    else:
        ln = longest_line(ps)
        if ln is None:
            raise UserError('The profile has no straight edge to turn around. Pick X, Y or Z axis.')
    base, d = ln
    try:
        nrm = ps.Faces[0].normalAt(0, 0) if ps.Faces else Part.Face(_closed_wires(profile)[0]).normalAt(0, 0)
        if abs(nrm.dot(d)) > 0.01:
            raise UserError('The axis must lie in the plane of the profile.')
    except UserError:
        raise
    except Exception:
        pass
    rv = doc.addObject('Part::Revolution', 'Turned')
    made.append(rv)
    rv.Source = profile
    rv.Base = base
    rv.Axis = d
    rv.Angle = float(angle)
    rv.Solid = True
    doc.recompute()
    _check(rv, 'The turned shape')
    hide(profile)
    report = ['Turned solid: %.1f mm long, %.1f mm max diameter' % _turned_size(rv.Shape, base, d)]
    result = rv
    tgt = target
    if tgt is None and width > 0 and (below > 0 or above > 0):
        L0, L1 = _span(rv.Shape, base, d)
        bx = doc.addObject('Part::Box', 'Block')
        made.append(bx)
        bx.Length, bx.Width, bx.Height = L1 - L0, float(width), float(below + above)
        rot = _frame(d)
        start = base + d * L0
        bx.Placement = App.Placement(start + rot.multVec(Vector(0, -width / 2.0, -below)), rot)
        tgt = bx
        report.append('Block %.1f x %.1f x %.1f mm (%.1f below and %.1f above the axis)'
                      % (L1 - L0, width, below + above, below, above))
    if tgt is not None:
        if mode == 'Cut from it':
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedCut')
        elif mode == 'Keep only common part':
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedCommon')
        else:
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedAdd')
        doc.recompute()
        _check(result, 'The %s step' % mode.lower())
        if mode != 'Add to it' and result.Shape.Volume < 1e-6:
            raise UserError('Nothing is left. Check the axis and the block size.')
        report.append('%s: volume %.0f mm3' % (mode, result.Shape.Volume))
    if body:
        make_body(doc, result, made)
        doc.recompute()
    return result, report


def _span(shape, base, d):
    vals = [(v.Point - base).dot(d) for v in shape.Vertexes]
    bb = shape.BoundBox
    for x in (bb.XMin, bb.XMax):
        for y in (bb.YMin, bb.YMax):
            for z in (bb.ZMin, bb.ZMax):
                vals.append((Vector(x, y, z) - base).dot(d))
    # bound box corners overshoot on round parts: use vertexes when present
    vv = [(v.Point - base).dot(d) for v in shape.Vertexes]
    if vv:
        return min(vv), max(vv)
    return min(vals), max(vals)


def _turned_size(shape, base, d):
    L0, L1 = _span(shape, base, d)
    r = 0.0
    for v in shape.Vertexes:
        p = v.Point - base
        r = max(r, (p - d * p.dot(d)).Length)
    return L1 - L0, 2 * r


# ---------------------------------------------------------------- 2. Taper face
def taper(doc, obj, faces, angle=5.0, neutral=None, reverse=False, made=None):
    made = [] if made is None else made
    if obj is None or not faces:
        raise UserError('Select the faces to taper on the part first (Ctrl+click for more).')
    if abs(angle) < 1e-6 or abs(angle) >= 89:
        raise UserError('Angle must be between 0.1 and 89 degrees.')
    src = obj.Shape
    for f in faces:
        if not f.startswith('Face'):
            raise UserError('Select faces only (not edges) for Taper Face.')
    b, tip = ensure_body(doc, obj, made)
    tshape = tip.Shape
    fn = faces if tip == obj else _faces_like(src, faces, tshape)
    if neutral is None:
        neutral = auto_neutral(tshape, fn)
    elif tip != obj:
        neutral = _faces_like(src, [neutral], tshape)[0]
    if neutral in fn:
        raise UserError('The base face cannot be one of the tapered faces.')
    dr = b.newObject('PartDesign::Draft', 'Taper')
    made.append(dr)
    dr.Base = (tip, fn)
    dr.NeutralPlane = (tip, [neutral])
    dr.Angle = float(abs(angle))
    dr.Reversed = bool(reverse) != (angle < 0)
    doc.recompute()
    _check(dr, 'The taper')
    return dr, ['%d face(s) tapered %.2f deg from %s' % (len(fn), abs(angle), neutral)]


def auto_neutral(shape, faces):
    """Lowest flat face that is square to the tapered faces (usually the bottom)."""
    dirs = []
    for n in faces:
        f = shape.getElement(n)
        try:
            u0, u1, v0, v1 = f.ParameterRange
            dirs.append(f.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
        except Exception:
            pass
    best = None
    for i, f in enumerate(shape.Faces):
        nm = 'Face%d' % (i + 1)
        if nm in faces:
            continue
        try:
            if 'Plane' not in f.Surface.TypeId:
                continue
            nv = f.normalAt(0, 0)
        except Exception:
            continue
        if any(abs(nv.dot(dd)) > 0.2 for dd in dirs):
            continue
        z = f.CenterOfMass.z if abs(nv.z) > 0.7 else f.CenterOfMass.dot(nv)
        score = (0 if abs(nv.z) > 0.7 else 1, z, -f.Area)
        if best is None or score < best[0]:
            best = (score, nm)
    if best is None:
        raise UserError('No flat base face found. Select one face as the base (it stays the same size).')
    return best[1]


# ---------------------------------------------------------------- 3. Curve blend
def shared_edges(shape, faces):
    if len(faces) != 2:
        return []
    a, b = shape.getElement(faces[0]), shape.getElement(faces[1])
    out = []
    for i, e in enumerate(shape.Edges):
        if any(e.isSame(x) for x in a.Edges) and any(e.isSame(x) for x in b.Edges):
            out.append('Edge%d' % (i + 1))
    return out


def max_radius(shape, edges, hi=None):
    es = [shape.getElement(n) for n in edges]
    def ok(r):
        try:
            s = shape.makeFillet(r, es)
            return s.isValid() and len(s.Solids) > 0
        except Exception:
            return False
    lo = 0.0
    hi = hi or max(1.0, min(e.Length for e in es))
    if ok(hi):
        return hi
    for _ in range(12):
        m = (lo + hi) / 2.0
        if ok(m):
            lo = m
        else:
            hi = m
    return lo


def blend(doc, obj, subs, radius=2.0, smooth=False, made=None):
    made = [] if made is None else made
    if obj is None or not subs:
        raise UserError('Select the two faces to join (or the edge between them) first.')
    src = obj.Shape
    faces = [s for s in subs if s.startswith('Face')]
    edges = [s for s in subs if s.startswith('Edge')]
    if faces:
        if len(faces) != 2:
            raise UserError('Select exactly two faces that touch.')
        edges += shared_edges(src, faces)
        if not edges:
            raise UserError('These two faces do not touch. Select two faces that meet at an edge.')
    mx = max_radius(src, edges)
    if smooth:
        radius = round(max(0.1, mx * 0.8), 2)
    if mx <= 0.05:
        raise UserError('This edge cannot be rounded (the faces meet too tightly).')
    if radius > mx + 1e-6:
        raise UserError('Radius too big. Max %.2f mm here.' % mx)
    b, tip = ensure_body(doc, obj, made)
    en = edges if tip == obj else _edges_like(src, edges, tip.Shape)
    fl = b.newObject('PartDesign::Fillet', 'Blend')
    made.append(fl)
    fl.Base = (tip, en)
    fl.Radius = float(radius)
    doc.recompute()
    _check(fl, 'The blend')
    return fl, ['%d edge(s) blended, radius %.2f mm (max %.2f mm)' % (len(en), radius, mx)]


# ---------------------------------------------------------------- 4. Profile loft
def loft(doc, profiles, ruled=False, closed=False, target=None, mode='Add to it', body=False, made=None):
    made = [] if made is None else made
    profiles = [p for p in profiles if p is not None]
    if len(profiles) < 2:
        raise UserError('Select a start shape and an end shape (2 or more closed profiles).')
    for p in profiles:
        if not _is_profile(p) or not _closed_wires(p):
            raise UserError('%s is not a closed profile.' % p.Label)
    lf = doc.addObject('Part::Loft', 'ProfileLoft')
    made.append(lf)
    lf.Sections = profiles
    lf.Solid = True
    lf.Ruled = bool(ruled)
    lf.Closed = bool(closed)
    doc.recompute()
    _check(lf, 'The loft')
    for p in profiles:
        hide(p)
    result = lf
    rep = ['Loft through %d profiles, volume %.0f mm3' % (len(profiles), lf.Shape.Volume)]
    if target is not None:
        result = _boolean(doc, mode, target, lf, made, 'LoftResult')
        doc.recompute()
        _check(result, 'The %s step' % mode.lower())
        rep.append('%s: volume %.0f mm3' % (mode, result.Shape.Volume))
    if body:
        make_body(doc, result, made)
        doc.recompute()
    return result, rep


# ================================================================ GUI
def _sel():
    """[(object, [sub names])] from the 3D selection."""
    out = []
    if Gui is None:
        return out
    for s in Gui.Selection.getSelectionEx():
        subs = [n.split('.')[-1] for n in s.SubElementNames]
        out.append((s.Object, [x for x in subs if x]))
    return out


class _Form(object):
    """Small dialog: fields + live preview + plain status line."""

    def __init__(self, title, intro, fields, build):
        from PySide import QtGui, QtCore
        self.QtGui = QtGui
        self.doc = App.ActiveDocument
        self.build = build
        self.made = []
        self.hidden = []
        self.d = QtGui.QDialog(LC.mw())
        self.d.setWindowTitle(title)
        self.d.setMinimumWidth(420)
        lay = QtGui.QVBoxLayout(self.d)
        lb = QtGui.QLabel(intro)
        lb.setWordWrap(True)
        lay.addWidget(lb)
        g = QtGui.QFormLayout()
        self.w = {}
        for key, label, kind, default, extra in fields:
            if kind == 'num':
                w = QtGui.QDoubleSpinBox()
                lo, hi, step, suf = extra
                w.setRange(lo, hi)
                w.setDecimals(2)
                w.setSingleStep(step)
                w.setSuffix(suf)
                w.setValue(default)
                w.valueChanged.connect(self.later)
            elif kind == 'choice':
                w = QtGui.QComboBox()
                w.addItems(list(extra))
                if default in extra:
                    w.setCurrentText(default)
                w.currentIndexChanged.connect(self.later)
            else:
                w = QtGui.QCheckBox()
                w.setChecked(bool(default))
                w.toggled.connect(self.later)
            g.addRow(label, w)
            self.w[key] = w
        lay.addLayout(g)
        self.status = QtGui.QLabel('')
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.d.accept)
        bb.rejected.connect(self.d.reject)
        self.ok = bb.button(QtGui.QDialogButtonBox.Ok)
        lay.addWidget(bb)
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.preview)

    def vals(self):
        out = {}
        for k, w in self.w.items():
            if isinstance(w, self.QtGui.QDoubleSpinBox):
                out[k] = w.value()
            elif isinstance(w, self.QtGui.QComboBox):
                out[k] = w.currentText()
            else:
                out[k] = w.isChecked()
        return out

    def later(self, *a):
        self.timer.start(350)

    def clear(self):
        for o in reversed(self.made):
            try:
                self.doc.removeObject(o.Name)
            except Exception:
                pass
        self.made = []
        for o in self.hidden:
            show(o)
        self.doc.recompute()

    def preview(self):
        self.clear()
        vis = [o for o in self.doc.Objects if getattr(getattr(o, 'ViewObject', None), 'Visibility', False)]
        try:
            res, rep = self.build(self.vals(), self.made)
            self.status.setStyleSheet('color: #2e7d32; font-weight: bold;')
            self.status.setText('Preview OK. ' + ' | '.join(rep))
            self.ok.setEnabled(True)
            self.report = rep
        except UserError as e:
            self.status.setStyleSheet('color: #c62828; font-weight: bold;')
            self.status.setText(str(e))
            self.ok.setEnabled(False)
        except Exception as e:
            LC.log('Shape Maker: %s' % e)
            self.status.setStyleSheet('color: #c62828; font-weight: bold;')
            self.status.setText('Could not make it with these values (%s). Try other values.' % e)
            self.ok.setEnabled(False)
        self.hidden = [o for o in vis if not getattr(o.ViewObject, 'Visibility', True)]

    def run(self):
        self.preview()
        ex = getattr(self.d, 'exec', None) or self.d.exec_
        if ex():
            self.doc.recompute()
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            LC.log('%s: %s' % (self.d.windowTitle(), ' | '.join(getattr(self, 'report', []))))
            return True
        self.clear()
        return False


def run_turned():
    if App.ActiveDocument is None:
        raise UserError('Open or make a part first.')
    sel = _sel()
    prof = [o for o, s in sel if _is_profile(o) and _closed_wires(o)]
    lines = [o for o, s in sel if _is_profile(o) and not _closed_wires(o)]
    solids = [o for o, s in sel if _is_solid(o)]
    if not prof:
        LC.info('Turned Profile', 'Select the closed half profile (sketch or DXF lines).\n'
                'Optional: Ctrl+click the axis line, and the block or part to cut / add.\n'
                'Then press Turned Profile again.')
        return
    tgt = solids[0] if solids else None
    fields = [('axis', 'Turn around', 'choice', 'Selected line' if lines else 'Longest straight edge',
               ('Longest straight edge', 'Selected line', 'X axis', 'Y axis', 'Z axis')),
              ('angle', 'Angle', 'num', 360.0, (1, 360, 15, ' deg')),
              ('mode', 'With the part / block', 'choice', 'Add to it', MODES)]
    if tgt is None:
        fields += [('width', 'New block width (0 = no block)', 'num', 0.0, (0, 10000, 1, ' mm')),
                   ('below', 'Block below axis', 'num', 0.0, (0, 10000, 1, ' mm')),
                   ('above', 'Block above axis', 'num', 0.0, (0, 10000, 1, ' mm'))]
    fields += [('body', 'Make editable Body', 'check', True, None)]

    def build(v, made):
        return turned(App.ActiveDocument, prof[0], v['axis'], lines[0] if lines else None, v['angle'], tgt,
                      v['mode'], v.get('width', 0), v.get('below', 0), v.get('above', 0), v['body'], made)
    _Form('Turned Profile', 'Profile: %s%s. The profile is turned around the axis; the result is cut from, '
          'added to or kept common with %s.' % (prof[0].Label, ' (axis: %s)' % lines[0].Label if lines else '',
                                                 tgt.Label if tgt else 'a new block (give its size) or nothing'),
          fields, build).run()


def run_taper():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = [(o, s) for o, s in _sel() if _is_solid(o)]
    if not sel or not [x for x in sel[0][1] if x.startswith('Face')]:
        LC.info('Taper Face', 'Click the faces to taper on the part (Ctrl+click for more), then press Taper Face.\n'
                'The base face stays the same size; the bottom face is used unless you pick one in the dialog.')
        return
    obj, subs = sel[0]
    faces = [x for x in subs if x.startswith('Face')]
    try:
        auto = auto_neutral(obj.Shape, faces)
    except UserError:
        auto = None
    others = ['Face%d' % (i + 1) for i in range(len(obj.Shape.Faces)) if 'Face%d' % (i + 1) not in faces]
    choices = (['%s (auto: bottom)' % auto] if auto else []) + others
    fields = [('angle', 'Taper angle', 'num', 5.0, (0.1, 89, 0.5, ' deg')),
              ('base', 'Base face (stays the same)', 'choice', choices[0], choices),
              ('rev', 'Taper the other way', 'check', False, None)]

    def build(v, made):
        nb = v['base'].split(' ')[0]
        return taper(App.ActiveDocument, obj, faces, v['angle'], nb, v['rev'], made)
    _Form('Taper Face', '%d face(s) on %s. Tip: the base face is highlighted by its name in the tree tool tip.'
          % (len(faces), obj.Label), fields, build).run()


def run_blend():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = [(o, s) for o, s in _sel() if _is_solid(o)]
    if not sel or not sel[0][1]:
        LC.info('Curve Blend', 'Click the two faces to join (for example the taper face and the curved face),\n'
                'or the edge between them, then press Curve Blend.')
        return
    obj, subs = sel[0]
    fields = [('smooth', 'Smooth (largest round that fits)', 'check', False, None),
              ('r', 'Radius', 'num', 2.0, (0.05, 1000, 0.5, ' mm'))]

    def build(v, made):
        return blend(App.ActiveDocument, obj, subs, v['r'], v['smooth'], made)
    _Form('Curve Blend', 'Joins %s on %s with a round. If the radius is too big you see the largest one that fits.'
          % (', '.join(subs), obj.Label), fields, build).run()


def run_loft():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = _sel()
    prof = [o for o, s in sel if _is_profile(o)]
    solids = [o for o, s in sel if _is_solid(o)]
    if len(prof) < 2:
        LC.info('Profile Loft', 'Ctrl+click the start shape and the end shape (and any shapes in between, in order).\n'
                'Optional: also click the part to add to or cut from. Then press Profile Loft.')
        return
    tgt = solids[0] if solids else None
    fields = [('ruled', 'Straight sides (ruled)', 'check', False, None)]
    if tgt is not None:
        fields.append(('mode', 'With %s' % tgt.Label, 'choice', 'Add to it', MODES))
    fields.append(('body', 'Make editable Body', 'check', tgt is None, None))

    def build(v, made):
        return loft(App.ActiveDocument, prof, v['ruled'], False, tgt, v.get('mode', 'Add to it'), v['body'], made)
    _Form('Profile Loft', 'Solid through: %s (in this order).' % ' > '.join(p.Label for p in prof), fields, build).run()


def menu():
    from PySide import QtGui
    m = QtGui.QMenu(LC.mw())
    for cmd, text, tip in (('Part_LiteTurned', 'Turned Profile', 'Half profile + axis: turned solid, cut / add with a block'),
                           ('Part_LiteTaper', 'Taper Face', 'Tilt faces by an angle'),
                           ('Part_LiteBlend', 'Curve Blend', 'Round between two faces'),
                           ('Part_LiteLoft', 'Profile Loft', 'Solid between a start and an end shape'),
                           (None, None, None),
                           ('Part_LiteTwoView', '2 or 3 Views to 3D', 'Front, top and side views to a solid')):
        if cmd is None:
            m.addSeparator()
            continue
        a = m.addAction(text)
        a.setToolTip(tip)
        a.triggered.connect(lambda checked=False, n=cmd: Gui.runCommand(n))
    m.exec_(QtGui.QCursor.pos())


def guard(title, fn):
    try:
        fn()
    except UserError as e:
        LC.info(title, str(e))
    except Exception as e:
        LC.fail(title, e)
