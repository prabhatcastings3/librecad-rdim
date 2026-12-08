# -*- coding: utf-8 -*-
# 2 Views to 3D (r2) - Built by A.S.P.
# Give two views of one part (PDF, DXF or sketch).
# 1. Outer outline of each view is pushed through -> common part = rough solid.
# 2. Every closed loop inside an outline (hole, slot, pocket, boss) is checked in the
#    OTHER view: lines at its edges tell if it is a through hole, a blind hole (depth)
#    or a raised boss. No lines -> made through (or skipped, your choice).
import os
import math
import FreeCAD as App
import FreeCADGui as Gui
from FreeCAD import Vector
from PySide import QtGui
import Part
import LiteCommon as LC

# 2D view (x right, y up) -> world. Rotation matrices (det +1), push direction = view normal.
VIEWS = {
    'Front':      (App.Matrix(1, 0, 0, 0,  0, 0, -1, 0,  0, 1, 0, 0,  0, 0, 0, 1), Vector(0, 1, 0)),
    'Top':        (App.Matrix(), Vector(0, 0, 1)),
    'Left side':  (App.Matrix(0, 0, -1, 0, -1, 0, 0, 0,  0, 1, 0, 0,  0, 0, 0, 1), Vector(1, 0, 0)),
    'Right side': (App.Matrix(0, 0, 1, 0,  1, 0, 0, 0,  0, 1, 0, 0,  0, 0, 0, 1), Vector(1, 0, 0)),
}
VIEW_NAMES = ('Front', 'Top', 'Left side', 'Right side')
_AX = (Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1))


def _mw():
    return LC.mw()


def _usable(o):
    try:
        return hasattr(o, 'Shape') and not o.Shape.isNull() and o.Shape.Edges and not o.Shape.Solids \
            and not getattr(o, 'LiteHiddenOf', None)
    except Exception:
        return False


# ---------------- loaders ----------------

def _dxf_units(path):
    """$INSUNITS -> mm factor (1 inch = 25.4)."""
    try:
        with open(path, 'r', errors='ignore') as fh:
            head = fh.read(200000)
        i = head.find('$INSUNITS')
        if i >= 0:
            parts = head[i:i + 80].split()
            code = int(parts[2]) if parts[1].strip() == '70' else int(parts[1])
            return {1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}.get(code, 1.0)
    except Exception:
        pass
    return 1.0


def _load_dxf(doc, path):
    before = set(o.Name for o in doc.Objects)
    err = None
    try:
        import importDXF
        try:
            import DxfIO
            with DxfIO._quiet_import(draft=False):
                importDXF.insert(path, doc.Name)
        except ImportError:
            importDXF.insert(path, doc.Name)
    except Exception as e:
        err = e
        try:
            import Import
            Import.insert(path, doc.Name)
            err = None
        except Exception as e2:
            err = e2
    new = [o for o in doc.Objects if o.Name not in before]
    if err is not None and not new:
        raise RuntimeError('DXF import is not available (%s). Draw the view as a sketch instead.' % err)
    edges = []
    for o in new:
        if hasattr(o, 'Shape') and not o.Shape.isNull():
            edges += [e.copy() for e in o.Shape.Edges]
    for o in reversed(new):
        try:
            doc.removeObject(o.Name)
        except Exception:
            pass
    if not edges:
        raise RuntimeError('No lines found in %s' % os.path.basename(path))
    comp = Part.Compound(edges)
    # FreeCAD 1.1 importer already converts $INSUNITS (inch etc.) to mm
    LC.log('DXF %s: %d lines, file units x%g' % (os.path.basename(path), len(edges), _dxf_units(path)))
    f = doc.addObject('Part::Feature', 'DXF')
    f.Label = 'DXF_' + os.path.splitext(os.path.basename(path))[0]
    f.Shape = comp
    doc.recompute()
    return f


def _scale_factor(txt):
    t = txt.replace(' ', '')
    try:
        a, b = t.split(':')
        return float(b) / float(a)
    except Exception:
        return 1.0


def _pdf_edges(group, k, snap):
    def V(p):
        key = (round(p[0] * k, 3), round(p[1] * k, 3))
        if key not in snap:
            snap[key] = Vector(key[0], key[1], 0)
        return snap[key]
    edges = []
    for sp in group:
        for seg in sp:
            try:
                if seg[0] == 'L':
                    a, b = V(seg[1]), V(seg[2])
                    if (a - b).Length > 1e-4:
                        edges.append(Part.LineSegment(a, b).toShape())
                else:
                    c = Part.BezierCurve()
                    c.setPoles([V(seg[1]), Vector(seg[2][0] * k, seg[2][1] * k, 0),
                                Vector(seg[3][0] * k, seg[3][1] * k, 0), V(seg[4])])
                    edges.append(c.toShape())
            except Exception:
                pass
    return edges


def _inside(b, p, m=1.0):
    return b[0] - m <= p[0] <= b[2] + m and b[1] - m <= p[1] <= b[3] + m


def _load_pdf(doc, path, scale_txt, page_no):
    import PdfVector
    with open(path, 'rb') as fh:
        d = PdfVector.read_page_full(fh.read(), page_no)
    paths, wh = d['paths'], d['wh']
    found_scale = PdfVector.find_scale(d['text'])
    if found_scale and scale_txt.replace(' ', '') in ('', '1:1'):
        scale_txt = found_scale
    views = PdfVector.split_views(paths, wh)
    if not views:
        raise RuntimeError('No drawing lines found. Is this PDF made from CAD (not scanned)? '
                           'For a scanned drawing use DXF or draw sketches.')
    widths = {}
    for i, sp in enumerate(paths):
        widths[id(sp)] = d['widths'][i] if i < len(d['widths']) else 1.0
    k = 25.4 / 72.0 * _scale_factor(scale_txt)
    snap = {}
    made = []
    # views drawn only in thin lines are dimensions, text or symbols: skip them
    gmax = []
    for group, bb in views:
        gmax.append(max([widths.get(id(sp), 1.0) for sp in group] or [1.0]))
    allw = sorted(set(round(w, 3) for w in widths.values())) or [1.0]
    if allw[-1] > allw[0] * 1.4:
        top = max(gmax)
        views = [v for v, m in zip(views, gmax) if m >= top * 0.75]
    base = os.path.splitext(os.path.basename(path))[0]
    for n, (group, bb) in enumerate(views[:9]):
        # thick lines = part outline. Thin = dims / text / hatch. Keep thick only when the view has both.
        ws = sorted(widths.get(id(sp), 1.0) for sp in group)
        wmax = ws[-1] if ws else 1.0
        thick = [sp for sp in group if widths.get(id(sp), 1.0) >= wmax * 0.7]
        thin_share = 1.0 - float(len(thick)) / max(1, len(group))
        use = thick if (wmax > ws[0] * 1.4 and len(thick) >= 4) else group
        edges = _pdf_edges(use, k, snap)
        if not edges:
            continue
        cx = (bb[0] + bb[2]) / 2.0 / wh[0]
        cy = (bb[1] + bb[3]) / 2.0 / wh[1]
        where = ('top' if cy > 0.55 else 'bottom' if cy < 0.45 else 'middle') + '-' + \
                ('left' if cx < 0.45 else 'right' if cx > 0.55 else 'centre')
        f = doc.addObject('Part::Feature', 'PDFView')
        f.Label = 'PDF view %d  %.0fx%.0f mm  %s' % (n + 1, (bb[2] - bb[0]) * k, (bb[3] - bb[1]) * k, where)
        f.Shape = Part.Compound(edges)
        f.addProperty('App::PropertyString', 'LitePdfBox', 'Lite', 'view box on the sheet (pt)')
        f.LitePdfBox = '%f %f %f %f' % tuple(bb)
        hid = [sp for sp in d['hidden'] if all(_inside(bb, seg[1]) for seg in sp)]
        if hid:
            he = _pdf_edges(hid, k, snap)
            if he:
                h = doc.addObject('Part::Feature', 'PDFHidden')
                h.Label = 'hidden lines of view %d' % (n + 1)
                h.Shape = Part.Compound(he)
                h.addProperty('App::PropertyLink', 'LiteHiddenOf', 'Lite', 'view these hidden lines belong to')
                h.LiteHiddenOf = f
                try:
                    h.ViewObject.Visibility = False
                except Exception:
                    pass
        LC.log('PDF view %d: %d lines (%s), thin-line share %.0f%%' %
               (n + 1, len(edges), 'thick only' if use is thick else 'all', thin_share * 100))
        made.append(f)
    doc.recompute()
    try:
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass
    return made, scale_txt


def guess_pair(objs, first_angle=True):
    """From PDF views: pick two that line up and name them. Returns (o1, t1, o2, t2) or None."""
    boxes = []
    for o in objs:
        try:
            b = [float(x) for x in o.LitePdfBox.split()]
            boxes.append((o, b, (b[2] - b[0]) * (b[3] - b[1])))
        except Exception:
            pass
    best = None
    for i in range(len(boxes)):
        for j in range(len(boxes)):
            if i >= j:
                continue
            (oa, a, sa), (ob, b, sb) = boxes[i], boxes[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            wx = min(a[2] - a[0], b[2] - b[0])
            wy = min(a[3] - a[1], b[3] - b[1])
            score = sa + sb
            if wx > 0 and ox > 0.6 * wx and oy <= 0:          # one above the other
                upper, lower = (oa, ob) if a[1] > b[1] else (ob, oa)
                pair = (upper, 'Front', lower, 'Top') if first_angle else (lower, 'Front', upper, 'Top')
            elif wy > 0 and oy > 0.6 * wy and ox <= 0:        # side by side
                left, right = (oa, ob) if a[0] < b[0] else (ob, oa)
                pair = (left, 'Front', right, 'Left side' if first_angle else 'Right side')
            else:
                continue
            if best is None or score > best[0]:
                best = (score, pair)
    return best[1] if best else None


# ---------------- geometry ----------------

def _flat(obj):
    shp = obj.Shape.copy()
    if obj.isDerivedFrom('Sketcher::SketchObject') or obj.isDerivedFrom('Part::Part2DObject'):
        try:
            pl = obj.getGlobalPlacement()
        except Exception:
            pl = obj.Placement
        shp.transformShape(pl.inverse().toMatrix())
    return shp


def _axis_index(v):
    a = [abs(v.x), abs(v.y), abs(v.z)]
    return a.index(max(a))


class View(object):
    def __init__(self, obj, vtype, mirror):
        import Planar
        self.obj, self.vtype = obj, vtype
        shp = _flat(obj)
        hid = None
        for o in obj.Document.Objects:
            if getattr(o, 'LiteHiddenOf', None) == obj:
                hid = o
                break
        hshp = _flat(hid) if hid is not None and hasattr(hid, 'Shape') else None
        if mirror:
            shp = shp.mirror(Vector(0, 0, 0), Vector(1, 0, 0))
            if hshp is not None:
                hshp = hshp.mirror(Vector(0, 0, 0), Vector(1, 0, 0))
        try:
            self.reg = Planar.Regions(shp)
        except Exception as e:
            raise RuntimeError('%s: %s. The outer boundary must be closed.' % (obj.Label, e))
        bb = _bb(self.reg.outline)
        self.shift = Vector(-bb.XMin, -bb.YMin, 0)      # align on the OUTLINE only
        self.m, self.d = VIEWS[vtype]
        self.dax = _axis_index(self.d)
        self.outline = self._w(self.reg.outline)
        self.islands = [self._w(f) for f in self.reg.islands]
        lines = list(self.reg.lines)
        if hshp is not None:
            lines += list(hshp.Edges)
        self.lines = []
        for e in lines:
            try:
                p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
                if (p1 - p0).Length > 1e-6 and abs(e.Length - (p1 - p0).Length) < 1e-4 * max(1.0, e.Length):
                    self.lines.append(self._w(Part.LineSegment(p0, p1).toShape()))
            except Exception:
                pass
        self.outline_edges = self.outline.Edges

    def _w(self, s):
        s = s.copy()
        s.translate(self.shift)
        s.transformShape(self.m)
        return s


def _bb(shape):
    try:
        return shape.optimalBoundingBox()
    except Exception:
        return shape.BoundBox


def _prism(face, d, lo, hi):
    """Push a 2D face (lying at 0 along d) from lo to hi along d."""
    f = face.copy()
    f.translate(d * lo)
    return f.extrude(d * (hi - lo))


def _evidence(island, A, B, tol):
    """Lines in view B at the edges of an island of view A. Returns (ranges, on_outline) or None."""
    dax = A.dax
    shared = [i for i in range(3) if i != dax and i != B.dax]
    if not shared:
        return None
    s = shared[0]
    bb = _bb(island)
    s0 = (bb.XMin, bb.YMin, bb.ZMin)[s]
    s1 = (bb.XMax, bb.YMax, bb.ZMax)[s]
    sides = {0: [], 1: []}
    for e in B.lines:
        p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
        v = p1 - p0
        if v.Length < 1e-6:
            continue
        v.normalize()
        if abs(abs(v[dax]) - 1.0) > 0.002:
            continue
        pos = (p0[s] + p1[s]) / 2.0
        rng = (min(p0[dax], p1[dax]), max(p0[dax], p1[dax]))
        for k, target in ((0, s0), (1, s1)):
            if abs(pos - target) <= tol:
                mid = (p0 + p1) * 0.5
                on = False
                for oe in B.outline_edges:
                    try:
                        if oe.distToShape(Part.Vertex(mid))[0] <= tol:
                            on = True
                            break
                    except Exception:
                        pass
                sides[k].append((rng, on))
    if not sides[0] or not sides[1]:
        return None
    allr = sides[0] + sides[1]
    lo = min(r[0][0] for r in allr)
    hi = max(r[0][1] for r in allr)
    on_outline = all(r[1] for r in allr)
    return (lo, hi), on_outline


def build(doc, o1, v1, o2, v2, mirror2=False, body=True, no_lines='through', o3=None, v3=None, mirror3=False):
    if v1 == v2 or (o3 is not None and v3 in (v1, v2)):
        raise RuntimeError('Pick different views (for example Front, Top and Side).')
    A = View(o1, v1, False)
    B = View(o2, v2, mirror2)
    VS = [A, B]
    if o3 is not None:
        VS.append(View(o3, v3, mirror3))
    if len(set(X.dax for X in VS)) != len(VS):
        raise RuntimeError('Left side and Right side look the same way. Use Front + Top + one Side.')
    for X in VS:   # all outlines start at 0 on the world axes they show (side views run the other way)
        b0 = _bb(X.outline)
        t = Vector(*[0 if i == X.dax else -(b0.XMin, b0.YMin, b0.ZMin)[i] for i in range(3)])
        if t.Length > 1e-9:
            X.outline = X.outline.copy()
            X.outline.translate(t)
            X.islands = [f.copy() for f in X.islands]
            for f in X.islands:
                f.translate(t)
            X.lines = [e.copy() for e in X.lines]
            for e in X.lines:
                e.translate(t)
            X.outline_edges = X.outline.Edges
    report = []
    # width check on the shared axis of each pair
    for i in range(len(VS)):
        for j in range(i + 1, len(VS)):
            P, Q = VS[i], VS[j]
            s = [k for k in range(3) if k not in (P.dax, Q.dax)][0]
            bp, bq = _bb(P.outline), _bb(Q.outline)
            lp = (bp.XLength, bp.YLength, bp.ZLength)[s]
            lq = (bq.XLength, bq.YLength, bq.ZLength)[s]
            if abs(lp - lq) > 0.03 * max(lp, lq):
                report.append('WARNING: %s and %s do not match in size (%.1f vs %.1f mm). Check the scale and the view types.'
                              % (P.vtype, Q.vtype, lp, lq))
    size = max(_bb(X.outline).DiagonalLength for X in VS)
    L = size * 3 + 10
    tol = max(0.2, size * 0.004)
    res = None
    for X in VS:
        pr = _prism(X.outline, X.d, -L / 2.0, L / 2.0)
        res = pr if res is None else res.common(pr)
    if res.isNull() or res.Volume < 1e-6:
        raise RuntimeError('The views do not overlap. Check the view types (Front / Top / Side) or tick Mirror.')
    sb = res.BoundBox
    ext = {0: (sb.XMin, sb.XMax), 1: (sb.YMin, sb.YMax), 2: (sb.ZMin, sb.ZMax)}
    n_through = n_blind = n_boss = n_guess = n_skip = 0
    cuts = []
    bosses = {}
    for X in VS:
        lo_all, hi_all = ext[X.dax]
        for isl in X.islands:
            ev = None
            for Y in VS:
                if Y is not X:
                    ev = _evidence(isl, X, Y, tol)
                    if ev is not None:
                        break
            if ev is None:
                if no_lines == 'through':
                    cuts.append(_prism(isl, X.d, lo_all - 1, hi_all + 1))
                    n_guess += 1
                else:
                    n_skip += 1
                continue
            (lo, hi), on_outline = ev
            if on_outline and (abs(hi - hi_all) <= tol or abs(lo - lo_all) <= tol) and hi - lo < (hi_all - lo_all) - tol:
                key = (X.vtype, round(lo, 2), round(hi, 2))
                bosses.setdefault(key, (X, lo, hi, []))[3].append(isl)
                n_boss += 1
                continue
            through = lo <= lo_all + tol and hi >= hi_all - tol
            a = lo_all - 1 if lo <= lo_all + tol else lo
            b = hi_all + 1 if hi >= hi_all - tol else hi
            cuts.append(_prism(isl, X.d, a, b))
            if through:
                n_through += 1
            else:
                n_blind += 1
                report.append('Hole / pocket from %s view: %.2f mm deep' % (X.vtype, hi - lo))
    for (vt, lo, hi), (X, lo, hi, isl) in bosses.items():
        lo_all, hi_all = ext[X.dax]
        slab_lo = lo if lo > lo_all + tol else lo_all - 1
        slab_hi = hi if hi < hi_all - tol else hi_all + 1
        box = Part.makeBox(1, 1, 1)
        span = [ext[i] for i in range(3)]
        p = [span[i][0] - 1 for i in range(3)]
        dims = [span[i][1] - span[i][0] + 2 for i in range(3)]
        p[X.dax] = slab_lo
        dims[X.dax] = slab_hi - slab_lo
        slab = Part.makeBox(dims[0], dims[1], dims[2], Vector(*p))
        keep = None
        for f in isl:
            pr = _prism(f, X.d, slab_lo - 1, slab_hi + 1)
            keep = pr if keep is None else keep.fuse(pr)
        cuts.append(slab.cut(keep))
    for c in cuts:
        try:
            r2 = res.cut(c)
            if not r2.isNull() and r2.Volume > 1e-6:
                res = r2
        except Exception as e:
            LC.log('2 Views: one cut skipped (%s)' % e)
    try:
        res = res.removeSplitter()
    except Exception:
        pass
    if n_through:
        report.append('%d through hole(s) / cut-out(s)' % n_through)
    if n_blind:
        report.append('%d hole(s) / pocket(s) with depth read from the other view' % n_blind)
    if n_boss:
        report.append('%d raised boss(es)' % n_boss)
    if n_guess:
        report.append('%d hole(s) had no lines in the other view: made THROUGH. Check them.' % n_guess)
    if n_skip:
        report.append('%d closed loop(s) had no lines in the other view: left solid.' % n_skip)
    nsk = sum(X.reg.skipped for X in VS)
    if nsk:
        report.append('%d small loose loop(s) outside the outline ignored (text, symbols).' % nsk)

    doc.openTransaction('Views to 3D')
    feat = doc.addObject('Part::Feature', 'Model3D')
    feat.Shape = res
    for o in (o1, o2, o3):
        if o is None:
            continue
        try:
            o.ViewObject.Visibility = False
        except Exception:
            pass
    b = None
    if body:
        try:
            b = doc.addObject('PartDesign::Body', 'Body')
            b.BaseFeature = feat
            try:
                feat.ViewObject.Visibility = False
            except Exception:
                pass
        except Exception as e:
            LC.log('2 Views to 3D: no Body (%s)' % e)
    doc.commitTransaction()
    doc.recompute()
    if b is not None:
        try:
            Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', b)
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(b)
        except Exception:
            pass
    try:
        Gui.SendMsgToActiveView('ViewFit')
        Gui.activeDocument().activeView().viewIsometric()
    except Exception:
        pass
    bb = res.BoundBox
    report.insert(0, 'Solid %.1f x %.1f x %.1f mm, volume %.0f mm3' % (bb.XLength, bb.YLength, bb.ZLength, res.Volume))
    LC.log('2 Views to 3D: ' + ' | '.join(report))
    return feat, report


# ---------------- dialog ----------------

class Dlg(QtGui.QDialog):
    def __init__(self, doc):
        QtGui.QDialog.__init__(self, _mw())
        self.doc = doc
        self.setWindowTitle('2 or 3 Views to 3D')
        lay = QtGui.QVBoxLayout(self)
        lay.addWidget(QtGui.QLabel('Pick two or three views of the same part (PDF, DXF or sketch).\n'
                                   'Each view needs a closed outer outline. Holes inside are found by themselves.'))
        pl = QtGui.QHBoxLayout()
        pb = QtGui.QPushButton('Load PDF (all views)...')
        pb.clicked.connect(lambda: LC.guard('2 Views to 3D', self.pdf))
        pl.addWidget(pb)
        pl.addWidget(QtGui.QLabel('Scale'))
        self.scale = QtGui.QComboBox()
        self.scale.setEditable(True)
        self.scale.addItems(['1:1', '1:2', '1:5', '1:10', '2:1', '5:1'])
        pl.addWidget(self.scale)
        pl.addWidget(QtGui.QLabel('Page'))
        self.page = QtGui.QSpinBox()
        self.page.setRange(1, 999)
        pl.addWidget(self.page)
        lay.addLayout(pl)
        pa = QtGui.QHBoxLayout()
        pa.addWidget(QtGui.QLabel('Projection'))
        self.angle = QtGui.QComboBox()
        self.angle.addItems(['1st angle (IS / ISO)', '3rd angle (ASME)'])
        pa.addWidget(self.angle)
        pa.addStretch(1)
        lay.addLayout(pa)
        g = QtGui.QGridLayout()
        self.obj, self.typ = [], []
        for i, default in enumerate(('Front', 'Top', 'Left side')):
            g.addWidget(QtGui.QLabel('View %d' % (i + 1) if i < 2 else 'View 3 (optional)'), i, 0)
            c = QtGui.QComboBox()
            c.setMinimumWidth(260)
            g.addWidget(c, i, 1)
            t = QtGui.QComboBox()
            t.addItems(list(VIEW_NAMES))
            t.setCurrentText(default)
            g.addWidget(t, i, 2)
            b = QtGui.QPushButton('Load DXF...')
            b.clicked.connect(lambda checked=False, k=i: LC.guard('2 Views to 3D', self.dxf, k))
            g.addWidget(b, i, 3)
            self.obj.append(c)
            self.typ.append(t)
        lay.addLayout(g)
        self.flip = QtGui.QCheckBox('Mirror view 2 (only if holes come out on the wrong side)')
        lay.addWidget(self.flip)
        self.flip3 = QtGui.QCheckBox('Mirror view 3')
        lay.addWidget(self.flip3)
        hl = QtGui.QHBoxLayout()
        hl.addWidget(QtGui.QLabel('Hole with no lines in the other view:'))
        self.nolines = QtGui.QComboBox()
        self.nolines.addItems(['Make it through', 'Leave solid'])
        hl.addWidget(self.nolines)
        hl.addStretch(1)
        lay.addLayout(hl)
        self.body = QtGui.QCheckBox('Make an editable Body (add pads, pockets, holes after)')
        self.body.setChecked(True)
        lay.addWidget(self.body)
        bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.fill()
        sel = [o for o in Gui.Selection.getSelection() if _usable(o)]
        for i, o in enumerate(sel[:3]):
            self.obj[i].setCurrentText(o.Label)

    def fill(self):
        self.items = [o for o in self.doc.Objects if _usable(o)]
        for k, c in enumerate(self.obj):
            cur = c.currentText()
            c.clear()
            if k == 2:
                c.addItem('(none)')
            c.addItems([o.Label for o in self.items])
            if cur:
                c.setCurrentText(cur)
            elif k < 2 and len(self.items) > k:
                c.setCurrentIndex(k)

    def dxf(self, k):
        p = QtGui.QFileDialog.getOpenFileName(self, 'DXF for view %d' % (k + 1), '', 'DXF (*.dxf)')
        p = p[0] if isinstance(p, tuple) else p
        if not p:
            return
        try:
            f = _load_dxf(self.doc, p)
        except Exception as e:
            LC.fail('2 Views to 3D', e)
            return
        self.fill()
        self.obj[k].setCurrentText(f.Label)

    def pdf(self):
        p = QtGui.QFileDialog.getOpenFileName(self, 'Drawing PDF', '', 'PDF (*.pdf)')
        p = p[0] if isinstance(p, tuple) else p
        if not p:
            return
        try:
            made, used_scale = _load_pdf(self.doc, p, self.scale.currentText(), self.page.value())
        except Exception as e:
            LC.fail('2 Views to 3D', 'PDF: %s' % e)
            return
        if used_scale != self.scale.currentText():
            self.scale.setCurrentText(used_scale)
        self.fill()
        pair = guess_pair(made, self.angle.currentIndex() == 0)
        msg = 'Found %d view(s). Scale used: %s.\n' % (len(made), used_scale)
        if pair:
            o1, t1, o2, t2 = pair
            self.obj[0].setCurrentText(o1.Label)
            self.typ[0].setCurrentText(t1)
            self.obj[1].setCurrentText(o2.Label)
            self.typ[1].setCurrentText(t2)
            msg += 'Picked: %s = %s, %s = %s. Change them if needed.' % (o1.Label, t1, o2.Label, t2)
        else:
            for k, f in enumerate(made[:2]):
                self.obj[k].setCurrentText(f.Label)
            msg += 'Pick View 1 and View 2 and set Front / Top / Side.'
        QtGui.QMessageBox.information(self, '2 Views to 3D', msg)

    def get(self, k):
        i = self.obj[k].currentIndex() - (1 if k == 2 else 0)
        return self.items[i] if 0 <= i < len(self.items) else None


def run():
    doc = App.ActiveDocument or App.newDocument('Part')
    d = Dlg(doc)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex():
        return
    o1, o2 = d.get(0), d.get(1)
    if o1 is None or o2 is None or o1 == o2:
        LC.info('2 Views to 3D', 'Pick two different views (PDF view, DXF or sketch).')
        return
    try:
        o3 = d.get(2)
        if o3 in (o1, o2):
            o3 = None
        feat, report = build(doc, o1, d.typ[0].currentText(), o2, d.typ[1].currentText(), d.flip.isChecked(),
                             d.body.isChecked(), 'through' if d.nolines.currentIndex() == 0 else 'skip',
                             o3, d.typ[2].currentText(), d.flip3.isChecked())
    except Exception as e:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        LC.fail('2 Views to 3D', e)
        return
    QtGui.QMessageBox.information(_mw(), '2 Views to 3D', 'Done.\n\n' + '\n'.join(report))
