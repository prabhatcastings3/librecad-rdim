# -*- coding: utf-8 -*-
# Lite Section Wizard - Built by A.S.P.
# One button: pick a type, click on the 2D view, pick the looking side. Done.
import math
import FreeCAD as App
import FreeCADGui as Gui
from FreeCAD import Vector
from PySide import QtGui, QtCore
import QuickSectionTool as QS
import LiteCommon as LC

TYPES = (
    ('Full', 'Full section', 'Click once where to cut.'),
    ('Half', 'Half section', 'Click the centre of the part.'),
    ('Offset', 'Offset (stepped) section', 'Click the corners of the cut line. Right-click to finish.'),
    ('Aligned', 'Aligned (bent) section', 'Click the points of the bent cut line. Right-click to finish.'),
    ('Detail', 'Detail (zoom circle)', 'Click the centre, then a point on the circle edge.'),
)
NEED = {'Full': 1, 'Half': 1, 'Detail': 2}
_active = [None]


def _mw():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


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


def _num(q):
    return LC.num(q)


def _view_xy(view):
    return LC.view_xy(view)


def _rez():
    try:
        return App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Rez').GetFloat('Resolution', 10.0) or 10.0
    except Exception:
        return 10.0


def _graphics_view():
    mw = _mw()
    mdi = mw.findChild(QtGui.QMdiArea) if mw else None
    sub = mdi.activeSubWindow() if mdi else None
    if sub is None or sub.widget() is None:
        return None
    gvs = sub.widget().findChildren(QtGui.QGraphicsView)
    return gvs[0] if gvs else None


class TypeDlg(QtGui.QDialog):
    def __init__(self, view):
        QtGui.QDialog.__init__(self, _mw())
        self.choice = None
        self.setWindowTitle('Section')
        lay = QtGui.QVBoxLayout(self)
        lay.addWidget(QtGui.QLabel('View: %s\nWhat type of section?' % view.Label))
        for key, text, hint in TYPES:
            b = QtGui.QPushButton(text)
            b.setMinimumHeight(34)
            b.setToolTip(hint)
            b.clicked.connect(lambda checked=False, k=key: self.pick(k))
            lay.addWidget(b)

    def pick(self, k):
        self.choice = k
        self.accept()


class Picker(QtCore.QObject):
    """Collects left clicks on the drawing page. Right-click or Enter = finish, Esc = cancel."""

    def __init__(self, gv, view, kind):
        QtCore.QObject.__init__(self)
        self.gv, self.view, self.kind = gv, view, kind
        self.pts = []
        self.marks = []
        self.need = NEED.get(kind)
        self.alive = True
        gv.viewport().installEventFilter(self)
        gv.installEventFilter(self)
        gv.setFocus()
        try:
            mdi = _mw().findChild(QtGui.QMdiArea)
            mdi.subWindowActivated.connect(self._tab_changed)
            self.mdi = mdi
        except Exception:
            self.mdi = None
        self.status('%s: %s  (Esc = cancel)' % (kind, dict((t[0], t[2]) for t in TYPES)[kind]))

    def status(self, msg):
        try:
            _mw().statusBar().showMessage(msg, 60000)
        except Exception:
            pass
        App.Console.PrintMessage('Section: %s\n' % msg)

    def _tab_changed(self, *a):
        if self.alive:
            self.stop()
            self.status('cancelled (page tab changed)')

    def stop(self):
        if not self.alive:
            return
        self.alive = False
        try:
            if self.mdi is not None:
                self.mdi.subWindowActivated.disconnect(self._tab_changed)
        except Exception:
            pass
        try:
            self.gv.viewport().removeEventFilter(self)
            self.gv.removeEventFilter(self)
        except Exception:
            pass
        try:
            sc = self.gv.scene()
            for m in self.marks:
                try:
                    sc.removeItem(m)
                except Exception:
                    pass
        except Exception:
            pass
        self.marks = []
        _active[0] = None

    def eventFilter(self, obj, ev):
        try:
            return self._event(obj, ev)
        except Exception as e:
            self.stop()
            LC.fail('Section', e)
            return True

    def _event(self, obj, ev):
        if not self.alive:
            return False
        t = ev.type()
        if t == QtCore.QEvent.KeyPress:
            if ev.key() == QtCore.Qt.Key_Escape:
                self.stop()
                self.status('cancelled')
                return True
            if ev.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self.finish()
                return True
        if t == QtCore.QEvent.MouseButtonPress and obj is self.gv.viewport():
            if ev.button() == QtCore.Qt.RightButton:
                self.finish()
                return True
            if ev.button() == QtCore.Qt.LeftButton:
                try:
                    p = ev.position().toPoint()
                except Exception:
                    p = ev.pos()
                sp = self.gv.mapToScene(p)
                self.add(sp)
                return True
        return False

    def add(self, sp):
        sc = self.gv.scene()
        r = 6.0
        pen = QtGui.QPen(QtGui.QColor(255, 140, 0))
        pen.setWidthF(2.0)
        self.marks.append(sc.addEllipse(sp.x() - r, sp.y() - r, 2 * r, 2 * r, pen))
        if self.pts:
            q = self.pts[-1][1]
            self.marks.append(sc.addLine(q.x(), q.y(), sp.x(), sp.y(), pen))
        f = _rez()
        u, v = LC.page_to_view(self.view, sp.x() / f, -sp.y() / f)
        self.pts.append(((u, v), QtCore.QPointF(sp)))
        if self.need and len(self.pts) >= self.need:
            self.finish()
        else:
            self.status('%d point(s). Next point, or right-click to finish.' % len(self.pts))

    def finish(self):
        pts = [p[0] for p in self.pts]
        self.stop()
        low = self.need or 2
        if len(pts) < low:
            self.status('not enough points, cancelled')
            return
        QtCore.QTimer.singleShot(0, lambda: LC.guard('Section', make, self.view, self.kind, pts))


def run():
    view, subs = QS._sel_view()
    if view is None:
        QtGui.QMessageBox.information(_mw(), 'Section', 'Click a view on the drawing page first, then press Section.')
        return
    if QS._page_of(view) is None:
        QtGui.QMessageBox.warning(_mw(), 'Section', 'View is not on a page.')
        return
    d = TypeDlg(view)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex() or not d.choice:
        return
    gv = _graphics_view()
    if gv is None:
        QtGui.QMessageBox.warning(_mw(), 'Section', 'Open the drawing page tab first.')
        return
    if _active[0] is not None:
        _active[0].stop()
    _active[0] = Picker(gv, view, d.choice)


def _p3(view, uv):
    x, y, z = _axes(view)
    return QS._centre(view) + x * uv[0] + y * uv[1]


def _ask_side(view, title):
    d = QS.Dlg(view)
    d.setWindowTitle(title)
    d.off.setEnabled(False)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex() or not d.choice:
        return None, None
    return d.choice, (d.sym.text().strip() or 'A')


def _profile(view, pts, sym):
    x, y, z = _axes(view)
    c = QS._centre(view)
    d = 0.0
    for s in view.Source:
        if hasattr(s, 'Shape') and not s.Shape.isNull():
            d = max(d, s.Shape.BoundBox.DiagonalLength / 2.0 + 5.0)
    import Part
    doc = view.Document
    sk = doc.addObject('Sketcher::SketchObject', 'CutLine')
    sk.Label = 'CutLine_%s_%s' % (view.Label, sym)
    sk.Placement = App.Placement(c + z * d, App.Rotation(x, y, z, 'ZXY'))
    for a, b in zip(pts[:-1], pts[1:]):
        sk.addGeometry(Part.LineSegment(Vector(a[0], a[1], 0), Vector(b[0], b[1], 0)), False)
    for i in range(len(pts) - 2):
        try:
            import Sketcher
            sk.addConstraint(Sketcher.Constraint('Coincident', i, 2, i + 1, 1))
        except Exception:
            pass
    try:
        sk.addProperty('App::PropertyLink', 'LiteBaseView', 'Lite', 'Drawing view this cut line is for')
        sk.LiteBaseView = view
    except Exception:
        pass
    doc.recompute()
    try:
        sk.ViewObject.Visibility = False
    except Exception:
        pass
    return sk


def _half(view, uv, side, sym):
    """Half section, linked to the model (updates when the part changes)."""
    x, y, z = _axes(view)
    o = _p3(view, uv)
    srcs = [s for s in view.Source if hasattr(s, 'Shape') and not s.Shape.isNull()]
    if not srcs:
        raise RuntimeError('no 3D shape in this view')
    doc = view.Document
    L = max(s.Shape.BoundBox.DiagonalLength for s in srcs) * 2 + 10
    sdir = {'Right': x, 'Left': x * -1, 'Up': y, 'Down': y * -1}[side]
    other = z.cross(sdir)
    box = doc.addObject('Part::Box', 'HalfCutTool_%s' % sym)
    box.Length = L
    box.Width = L
    box.Height = L
    rot = App.Rotation(App.Matrix(sdir.x, other.x, z.x, 0, sdir.y, other.y, z.y, 0, sdir.z, other.z, z.z, 0, 0, 0, 0, 1))
    box.Placement = App.Placement(o - other * (L / 2.0), rot)
    if len(srcs) == 1:
        base = srcs[0]
    else:
        base = doc.addObject('Part::Compound', 'HalfBase_%s' % sym)
        base.Links = srcs
    cut = doc.addObject('Part::Cut', 'HalfSection_%s' % sym)
    cut.Base = base
    cut.Tool = box
    doc.recompute()
    for ob in (box, cut) + ((base,) if base not in srcs else ()):
        try:
            ob.ViewObject.Visibility = False
        except Exception:
            pass
    for s in srcs:
        try:
            s.ViewObject.Visibility = True
        except Exception:
            pass
    if cut.Shape.isNull() or cut.Shape.Volume < 1e-6:
        raise RuntimeError('half cut gave an empty part, click nearer the centre')
    hv = doc.addObject('TechDraw::DrawViewPart', 'HalfSection')
    page = QS._page_of(view)
    page.addView(hv)
    hv.Source = [cut]
    hv.Direction = view.Direction
    if hasattr(view, 'XDirection'):
        hv.XDirection = view.XDirection
    hv.ScaleType = view.ScaleType
    hv.Scale = LC.view_scale(view)
    hv.Label = 'Half Section %s-%s' % (sym, sym)
    px, py = LC.free_spot(page, view, 'Right', skip=hv.Name)
    hv.X = px
    hv.Y = py
    return hv


def make(view, kind, pts):
    doc = view.Document
    try:
        if kind == 'Detail':
            (u0, v0), (u1, v1) = pts[0], pts[1]
            sym = LC.next_letter(doc)
            doc.openTransaction('Detail')
            dv = doc.addObject('TechDraw::DrawViewDetail', 'Detail')
            QS._page_of(view).addView(dv)
            dv.Source = view.Source
            dv.BaseView = view
            dv.Direction = view.Direction
            if hasattr(view, 'XDirection'):
                dv.XDirection = view.XDirection
            dv.AnchorPoint = Vector(u0, v0, 0)
            dv.Radius = max(1.0, math.hypot(u1 - u0, v1 - v0))
            dv.ScaleType = 'Custom'
            dv.Scale = LC.view_scale(view) * 2.0
            dv.Reference = sym
            dv.Label = 'Detail %s' % sym
            r2 = dv.Radius * dv.Scale + 5
            px, py = LC.free_spot(QS._page_of(view), view, 'Right', (r2, r2), skip=dv.Name)
            dv.X = px
            dv.Y = py
            doc.commitTransaction()
        elif kind == 'Half':
            side, sym = _ask_side(view, 'Half Section: which half is cut?')
            if side is None:
                return
            doc.openTransaction('Half Section')
            _half(view, pts[0], side, sym)
            doc.commitTransaction()
        else:
            side, sym = _ask_side(view, '%s Section: which way do you look?' % kind)
            if side is None:
                return
            doc.openTransaction('%s Section' % kind)
            if kind == 'Full':
                normal, xdir = QS._section_dirs(view, side)
                c = QS._centre(view)
                o = _p3(view, pts[0])
                origin = c + normal * normal.dot(o - c)
                QS.create_section(view, side, sym, origin)
            else:
                sk = _profile(view, pts, sym)
                if not QS.cut_crosses(view, sk):
                    raise RuntimeError('the cut line does not cross the part. Click points across the part.')
                QS.create_section(view, side, sym, QS._centre(view), sk,
                                  'Aligned' if kind == 'Aligned' else 'Offset')
            doc.commitTransaction()
    except Exception as e:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        LC.fail('Section', e)
        return
    doc.recompute()
    App.Console.PrintMessage('Section: %s done.\n' % kind)
