# -*- coding: utf-8 -*-
# 2 Views to 3D - Built by A.S.P.
# Give two views (sketches or DXF): front + top, or front + side.
# Each view is pushed through the part, the common part becomes the 3D solid.
import os
import FreeCAD as App
import FreeCADGui as Gui
from FreeCAD import Vector
from PySide import QtGui
import Part

# 2D (x, y) -> 3D axes for each view, and the push direction
MAPS = {
    'Front': (App.Matrix(1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1), Vector(0, 1, 0)),
    'Top':   (App.Matrix(), Vector(0, 0, 1)),
    'Side':  (App.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1), Vector(1, 0, 0)),
}


def _mw():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


def _usable(o):
    try:
        return hasattr(o, 'Shape') and not o.Shape.isNull() and o.Shape.Edges and not o.Shape.Solids
    except Exception:
        return False


def _load_dxf(doc, path):
    before = set(o.Name for o in doc.Objects)
    try:
        import importDXF
        importDXF.insert(path, doc.Name)
    except Exception:
        try:
            import Import
            Import.insert(path, doc.Name)
        except Exception as e:
            raise RuntimeError('DXF import is not available (%s). Draw the view as a sketch instead.' % e)
    new = [o for o in doc.Objects if o.Name not in before]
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
    f = doc.addObject('Part::Feature', 'DXF')
    f.Label = 'DXF_' + os.path.splitext(os.path.basename(path))[0]
    f.Shape = Part.Compound(edges)
    doc.recompute()
    return f


def _scale_factor(txt):
    t = txt.replace(' ', '')
    try:
        a, b = t.split(':')
        return float(b) / float(a)
    except Exception:
        return 1.0


def _load_pdf(doc, path, scale_txt, page_no):
    import PdfVector
    with open(path, 'rb') as fh:
        paths, wh = PdfVector.read_page(fh.read(), page_no)
    views = PdfVector.split_views(paths, wh)
    if not views:
        raise RuntimeError('No drawing lines found. Is this PDF made from CAD (not scanned)?')
    k = 25.4 / 72.0 * _scale_factor(scale_txt)
    snap = {}

    def V(p):
        key = (round(p[0] * k, 3), round(p[1] * k, 3))
        if key not in snap:
            snap[key] = Vector(key[0], key[1], 0)
        return snap[key]

    made = []
    base = os.path.splitext(os.path.basename(path))[0]
    for n, (group, bb) in enumerate(views[:9]):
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
        if not edges:
            continue
        cx = (bb[0] + bb[2]) / 2.0 / wh[0]
        cy = (bb[1] + bb[3]) / 2.0 / wh[1]
        where = ('top' if cy > 0.55 else 'bottom' if cy < 0.45 else 'middle') + '-' + \
                ('left' if cx < 0.45 else 'right' if cx > 0.55 else 'centre')
        f = doc.addObject('Part::Feature', 'PDFView')
        f.Label = 'PDF view %d  %.0fx%.0f mm  %s' % (n + 1, (bb[2] - bb[0]) * k, (bb[3] - bb[1]) * k, where)
        f.Shape = Part.Compound(edges)
        made.append(f)
    doc.recompute()
    try:
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass
    return made


def _face(obj, flip=None):
    shp = obj.Shape.copy()
    if obj.isDerivedFrom('Sketcher::SketchObject') or obj.isDerivedFrom('Part::Part2DObject'):
        shp.transformShape(obj.Placement.inverse().toMatrix())
    if flip == 'y':
        shp = shp.mirror(Vector(0, 0, 0), Vector(0, 1, 0))
    elif flip == 'x':
        shp = shp.mirror(Vector(0, 0, 0), Vector(1, 0, 0))
    wires = []
    try:
        groups = Part.sortEdges(shp.Edges, 0.05)
    except Exception:
        groups = Part.sortEdges(shp.Edges)
    for grp in groups:
        w = Part.Wire(grp)
        if w.isClosed():
            wires.append(w)
    if not wires:
        raise RuntimeError('%s has no closed outline. Close the outer boundary.' % obj.Label)
    face = Part.makeFace(wires, 'Part::FaceMakerBullseye')
    return face


def build(doc, o1, v1, o2, v2, flip2, body):
    if v1 == v2:
        raise RuntimeError('Pick two different views (for example Front and Top).')
    solids = []
    size = 0.0
    for o, v, fl in ((o1, v1, None), (o2, v2, flip2)):
        flip = None
        if fl:
            flip = 'x' if v == 'Side' else 'y'
        f = _face(o, flip)
        m, d = MAPS[v]
        f.transformShape(m)
        bb = f.BoundBox
        f.translate(Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
        size = max(size, bb.DiagonalLength)
        solids.append((f, d))
    L = size * 3 + 10
    pr = []
    for f, d in solids:
        f.translate(d * (-L / 2.0))
        pr.append(f.extrude(d * L))
    res = pr[0].common(pr[1])
    if res.isNull() or res.Volume < 1e-6:
        raise RuntimeError('The two views do not overlap. Check view types, or tick Flip.')
    res = res.removeSplitter()
    doc.openTransaction('2 Views to 3D')
    feat = doc.addObject('Part::Feature', 'Model3D')
    feat.Shape = res
    for o in (o1, o2):
        try:
            o.ViewObject.Visibility = False
        except Exception:
            pass
    if body:
        try:
            b = doc.addObject('PartDesign::Body', 'Body')
            b.BaseFeature = feat
            feat.ViewObject.Visibility = False
        except Exception as e:
            App.Console.PrintWarning('2 Views to 3D: no Body (%s)\n' % e)
    doc.commitTransaction()
    doc.recompute()
    try:
        Gui.SendMsgToActiveView('ViewFit')
        Gui.activeDocument().activeView().viewIsometric()
    except Exception:
        pass
    return feat


class Dlg(QtGui.QDialog):
    def __init__(self, doc):
        QtGui.QDialog.__init__(self, _mw())
        self.doc = doc
        self.setWindowTitle('2 Views to 3D')
        lay = QtGui.QVBoxLayout(self)
        lay.addWidget(QtGui.QLabel('Pick two views of the same part (PDF, DXF or sketch).\n'
                                   'Each view must have a closed outer outline. Holes inside are fine.'))
        pl = QtGui.QHBoxLayout()
        pb = QtGui.QPushButton('Load PDF (all views)...')
        pb.clicked.connect(self.pdf)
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
        g = QtGui.QGridLayout()
        self.obj, self.typ = [], []
        for i, default in enumerate(('Front', 'Top')):
            g.addWidget(QtGui.QLabel('View %d' % (i + 1)), i, 0)
            c = QtGui.QComboBox()
            g.addWidget(c, i, 1)
            t = QtGui.QComboBox()
            t.addItems(['Front', 'Top', 'Side'])
            t.setCurrentText(default)
            g.addWidget(t, i, 2)
            b = QtGui.QPushButton('Load DXF...')
            b.clicked.connect(lambda checked=False, k=i: self.dxf(k))
            g.addWidget(b, i, 3)
            self.obj.append(c)
            self.typ.append(t)
        lay.addLayout(g)
        self.flip = QtGui.QCheckBox('Flip view 2 (use if holes come out on the wrong side)')
        lay.addWidget(self.flip)
        self.body = QtGui.QCheckBox('Make an editable Body (add pads, pockets, holes after)')
        self.body.setChecked(True)
        lay.addWidget(self.body)
        bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.fill()
        sel = [o for o in Gui.Selection.getSelection() if _usable(o)]
        for i, o in enumerate(sel[:2]):
            self.obj[i].setCurrentText(o.Label)

    def fill(self):
        self.items = [o for o in self.doc.Objects if _usable(o)]
        for k, c in enumerate(self.obj):
            cur = c.currentText()
            c.clear()
            c.addItems([o.Label for o in self.items])
            if cur:
                c.setCurrentText(cur)
            elif len(self.items) > k:
                c.setCurrentIndex(k)

    def dxf(self, k):
        p = QtGui.QFileDialog.getOpenFileName(self, 'DXF for view %d' % (k + 1), '', 'DXF (*.dxf)')
        p = p[0] if isinstance(p, tuple) else p
        if not p:
            return
        try:
            f = _load_dxf(self.doc, p)
        except Exception as e:
            QtGui.QMessageBox.warning(self, '2 Views to 3D', str(e))
            return
        self.fill()
        self.obj[k].setCurrentText(f.Label)

    def pdf(self):
        p = QtGui.QFileDialog.getOpenFileName(self, 'Drawing PDF', '', 'PDF (*.pdf)')
        p = p[0] if isinstance(p, tuple) else p
        if not p:
            return
        try:
            made = _load_pdf(self.doc, p, self.scale.currentText(), self.page.value())
        except Exception as e:
            QtGui.QMessageBox.warning(self, '2 Views to 3D', 'PDF: %s' % e)
            return
        self.fill()
        for k, f in enumerate(made[:2]):
            self.obj[k].setCurrentText(f.Label)
        QtGui.QMessageBox.information(self, '2 Views to 3D',
                                      'Found %d view(s). Each is named with its size and place on the sheet.\n'
                                      'Pick View 1 and View 2 and set Front / Top / Side.' % len(made))

    def get(self, k):
        i = self.obj[k].currentIndex()
        return self.items[i] if 0 <= i < len(self.items) else None


def run():
    doc = App.ActiveDocument or App.newDocument('Part')
    d = Dlg(doc)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex():
        return
    o1, o2 = d.get(0), d.get(1)
    if o1 is None or o2 is None or o1 == o2:
        QtGui.QMessageBox.information(_mw(), '2 Views to 3D', 'Pick two different views (sketch or DXF).')
        return
    try:
        build(doc, o1, d.typ[0].currentText(), o2, d.typ[1].currentText(), d.flip.isChecked(), d.body.isChecked())
    except Exception as e:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        QtGui.QMessageBox.warning(_mw(), '2 Views to 3D', str(e))
