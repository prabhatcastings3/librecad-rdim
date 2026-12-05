# -*- coding: utf-8 -*-
# Lite Complex Section - Built by A.S.P.
# Select the view OR the CutLine sketch (or both), pick the looking direction, done.
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui
import QuickSectionTool as QS


def _mw():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


def _is_view(o):
    return o.isDerivedFrom('TechDraw::DrawViewPart') and not o.isDerivedFrom('TechDraw::DrawViewSection')


def _is_profile(o):
    return o.isDerivedFrom('Sketcher::SketchObject') or o.isDerivedFrom('Part::Part2DObject')


def _find(doc):
    view = sk = None
    for o in Gui.Selection.getSelection():
        if view is None and _is_view(o):
            view = o
        elif sk is None and _is_profile(o):
            sk = o
    if sk is not None and view is None:
        view = getattr(sk, 'LiteBaseView', None)
    if view is not None and sk is None:
        cands = [o for o in doc.Objects if _is_profile(o) and getattr(o, 'LiteBaseView', None) == view]
        if cands:
            sk = cands[-1]
    return view, sk


def run():
    doc = App.ActiveDocument
    if doc is None:
        return
    view, sk = _find(doc)
    mw = _mw()
    if view is None:
        QtGui.QMessageBox.information(mw, 'Complex Section', 'Select the drawing view (or its CutLine sketch) first.')
        return
    if sk is None:
        QtGui.QMessageBox.information(mw, 'Complex Section',
                                      'No cut line found for this view.\nPress Cut Line first, draw the polyline, press Close.')
        return
    page = QS._page_of(view)
    if page is None:
        QtGui.QMessageBox.warning(mw, 'Complex Section', 'View is not on a page.')
        return
    d = QS.Dlg(view)
    d.setWindowTitle('Complex Section  (cut line: %s)' % sk.Label)
    d.off.setEnabled(False)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex() or not d.choice:
        return
    name = d.choice
    import LiteCommon
    if not QS.cut_crosses(view, sk):
        LiteCommon.info('Complex Section', 'The cut line %s does not cross the part.\nEdit it so it goes through the part.' % sk.Label)
        return
    doc.openTransaction('Complex Section')
    try:
        sym = d.sym.text().strip() or QS._next_symbol(doc)
        QS.create_section(view, name, sym, QS._centre(view), sk, 'Offset')
        try:
            sk.ViewObject.Visibility = False
        except Exception:
            pass
        doc.commitTransaction()
    except Exception as e:
        doc.abortTransaction()
        LiteCommon.fail('Complex Section', e)
        return
    doc.recompute()
