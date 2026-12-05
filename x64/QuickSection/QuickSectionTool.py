# -*- coding: utf-8 -*-
# Quick Section for FreeCAD 1.x (Python 3, PySide6 via FreeCAD's PySide shim)
import string
import FreeCAD as App
import FreeCADGui as Gui
from FreeCAD import Vector
from PySide import QtGui, QtCore


def _mw():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


def _sel_view():
    for s in Gui.Selection.getSelectionEx():
        o = s.Object
        if o.isDerivedFrom('TechDraw::DrawViewPart') and not o.isDerivedFrom('TechDraw::DrawViewSection'):
            return o, s.SubElementNames
    return None, []


def _page_of(view):
    for o in view.InList:
        if o.isDerivedFrom('TechDraw::DrawPage'):
            return o
        if o.isDerivedFrom('TechDraw::DrawProjGroup'):
            for p in o.InList:
                if p.isDerivedFrom('TechDraw::DrawPage'):
                    return p
    return None


def _section_dirs(view, name):
    # Same result as 0.18 getSectionVector, built from the view's own axes.
    # Returns (section normal, section XDirection).
    z = Vector(view.Direction)
    z.normalize()
    x = Vector(view.XDirection) if hasattr(view, 'XDirection') else Vector(1, 0, 0)
    if x.Length < 1e-9 or abs(x.dot(z)) > 0.999:
        x = Vector(1, 0, 0) if abs(z.x) < 0.9 else Vector(0, 1, 0)
    x = x - z * x.dot(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    return {'Up': (y * -1, x), 'Down': (y, x),
            'Left': (x, z * -1), 'Right': (x * -1, z)}[name]


def _centre(view):
    bb = None
    for s in view.Source:
        if hasattr(s, 'Shape') and not s.Shape.isNull():
            b = s.Shape.BoundBox
            if bb is None:
                bb = App.BoundBox(b)
            else:
                bb.add(b)
    return bb.Center if bb else Vector(0, 0, 0)


def _next_symbol(doc):
    import LiteCommon
    return LiteCommon.next_letter(doc)


def _axes(view):
    z = Vector(view.Direction)
    z.normalize()
    x = Vector(view.XDirection) if hasattr(view, 'XDirection') else Vector(1, 0, 0)
    if x.Length < 1e-9 or abs(x.dot(z)) > 0.999:
        x = Vector(1, 0, 0) if abs(z.x) < 0.9 else Vector(0, 1, 0)
    x = x - z * x.dot(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    return x, y, z


def cut_crosses(view, sk):
    """True when the cut line really goes through the part."""
    import Part
    shapes = [s.Shape for s in view.Source if hasattr(s, 'Shape') and not s.Shape.isNull()]
    if not shapes or sk is None or sk.Shape.isNull() or not sk.Shape.Edges:
        return False
    x, y, z = _axes(view)
    d = max(s.BoundBox.DiagonalLength for s in shapes) * 2 + 10
    w = sk.Shape.copy()
    w.translate(z * d)
    face = w.extrude(z * (-2 * d))
    for s in shapes:
        try:
            if s.section(face).Edges:
                return True
        except Exception:
            return True   # cannot check: do not block
    return False


def create_section(view, side, sym, origin, sk=None, strategy='Offset'):
    """One place that makes every section view (full, offset, aligned)."""
    import LiteCommon
    page = _page_of(view)
    doc = view.Document
    normal, xdir = _section_dirs(view, side)
    if sk is None:
        sec = doc.addObject('TechDraw::DrawViewSection', 'Section')
    else:
        sec = doc.addObject('TechDraw::DrawComplexSection', 'ComplexSection')
        sec.CuttingToolWireObject = sk
        sec.ProjectionStrategy = strategy
    sec.Source = view.Source
    sec.BaseView = view
    sec.ScaleType = view.ScaleType
    page.addView(sec)
    sec.Scale = LiteCommon.view_scale(view)
    sec.SectionDirection = side
    sec.Direction = normal
    sec.SectionNormal = normal
    if hasattr(sec, 'XDirection'):
        sec.XDirection = xdir
    sec.SectionOrigin = origin
    sec.SectionSymbol = sym
    sec.Label = 'Section %s-%s' % (sym, sym)
    x, y = LiteCommon.free_spot(page, view, side, skip=sec.Name)
    sec.X = x
    sec.Y = y
    return sec


class Dlg(QtGui.QDialog):
    def __init__(self, view):
        QtGui.QDialog.__init__(self, _mw())
        self.view = view
        self.choice = None
        self.setWindowTitle('Quick Section')
        lay = QtGui.QVBoxLayout(self)
        lay.addWidget(QtGui.QLabel('Section of: %s\nClick the direction to look:' % view.Label))
        g = QtGui.QGridLayout()
        for name, r, c, t in (('Up', 0, 1, u'\u2191 Up'), ('Left', 1, 0, u'\u2190 Left'),
                              ('Right', 1, 2, u'Right \u2192'), ('Down', 2, 1, u'\u2193 Down')):
            b = QtGui.QPushButton(t)
            b.setMinimumHeight(36)
            b.clicked.connect(lambda checked=False, n=name: self.pick(n))
            g.addWidget(b, r, c)
        lay.addLayout(g)
        f = QtGui.QFormLayout()
        self.off = QtGui.QDoubleSpinBox()
        self.off.setRange(-100000, 100000)
        self.off.setDecimals(3)
        self.off.setSuffix(' mm')
        f.addRow('Cut offset from centre', self.off)
        self.sym = QtGui.QLineEdit(_next_symbol(view.Document))
        self.sym.setMaxLength(3)
        f.addRow('Label', self.sym)
        lay.addLayout(f)

    def pick(self, name):
        self.choice = name
        self.accept()


def run():
    view, subs = _sel_view()
    if view is None:
        QtGui.QMessageBox.information(_mw(), 'Quick Section',
                                      'Select a view on the drawing page first.')
        return
    page = _page_of(view)
    if page is None:
        QtGui.QMessageBox.warning(_mw(), 'Quick Section', 'View is not on a page.')
        return
    d = Dlg(view)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex() or not d.choice:
        return
    doc = view.Document
    doc.openTransaction('Quick Section')
    try:
        name = d.choice
        normal, xdir = _section_dirs(view, name)
        origin = _centre(view) + normal * d.off.value()
        sym = d.sym.text().strip() or _next_symbol(doc)
        create_section(view, name, sym, origin)
        doc.commitTransaction()
    except Exception as e:
        doc.abortTransaction()
        import LiteCommon
        LiteCommon.fail('Quick Section', e)
        return
    doc.recompute()
