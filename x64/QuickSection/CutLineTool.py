# -*- coding: utf-8 -*-
# Cut Line for FreeCAD Lite x64 - Built by A.S.P.
# Select any TechDraw view, press Cut Line: a new sketch opens on a plane facing
# that view, ready for the section polyline used by Complex Section.
import FreeCAD as App
import FreeCADGui as Gui
from FreeCAD import Vector
from PySide import QtGui


def _mw():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


def _sel_view():
    for s in Gui.Selection.getSelectionEx():
        o = s.Object
        if o.isDerivedFrom('TechDraw::DrawViewPart') and not o.isDerivedFrom('TechDraw::DrawViewSection'):
            return o
    return None


def _bbox(view):
    bb = None
    for s in view.Source:
        if hasattr(s, 'Shape') and not s.Shape.isNull():
            if bb is None:
                bb = App.BoundBox(s.Shape.BoundBox)
            else:
                bb.add(s.Shape.BoundBox)
    return bb


def _show_3d():
    try:
        Gui.activateView('Gui::View3DInventor', True)
        return
    except Exception:
        pass
    mw = _mw()
    mdi = mw.findChild(QtGui.QMdiArea)
    if mdi is None:
        return
    for w in mdi.subWindowList():
        if w.widget() is not None and w.widget().metaObject().className() == 'Gui::View3DInventor':
            mdi.setActiveSubWindow(w)
            return


def run():
    view = _sel_view()
    if view is None:
        QtGui.QMessageBox.information(_mw(), 'Cut Line',
                                      'Select a view on the drawing page first (front, top, side, any).')
        return
    doc = view.Document
    z = Vector(view.Direction)
    z.normalize()
    x = Vector(view.XDirection) if hasattr(view, 'XDirection') else Vector(1, 0, 0)
    if x.Length < 1e-9 or abs(x.dot(z)) > 0.999:
        x = Vector(1, 0, 0) if abs(z.x) < 0.9 else Vector(0, 1, 0)
    x = x - z * x.dot(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    bb = _bbox(view)
    c = bb.Center if bb else Vector(0, 0, 0)
    d = (bb.DiagonalLength / 2.0 + 5.0) if bb else 0.0
    origin = c + z * d          # sketch sits just in front of the part, facing the view
    doc.openTransaction('Cut Line')
    try:
        sk = doc.addObject('Sketcher::SketchObject', 'CutLine')
        sk.Label = 'CutLine_%s' % view.Label
        sk.Placement = App.Placement(origin, App.Rotation(x, y, z, 'ZXY'))
        try:
            sk.addProperty('App::PropertyLink', 'LiteBaseView', 'Lite', 'Drawing view this cut line is for')
            sk.LiteBaseView = view
        except Exception:
            pass
        doc.commitTransaction()
    except Exception as e:
        doc.abortTransaction()
        QtGui.QMessageBox.warning(_mw(), 'Cut Line', 'Failed: %s' % e)
        return
    doc.recompute()
    _show_3d()
    try:
        Gui.ActiveDocument.setEdit(sk.Name)
    except Exception as e:
        App.Console.PrintWarning('Cut Line: open the sketch %s by double-click (%s)\n' % (sk.Label, e))
    App.Console.PrintMessage(
        'Cut Line: draw an OPEN polyline across the part, press Close, then on the page '
        'select the view + %s and press Complex Section.\n' % sk.Label)
