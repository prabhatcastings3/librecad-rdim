# FreeCAD Lite r19 tutorial: drives the real GUI scene by scene while the screen is recorded.
# Each scene is a generator that yields seconds to wait. Timeline -> TUT_OUT/timeline.json.
import os
import sys
import json
import time
import math
import traceback
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui, QtCore

HERE = os.environ.get('TUT_DIR', os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('TUT_OUT', '/tmp/tut')
os.makedirs(OUT, exist_ok=True)
SCRIPT = json.load(open(os.path.join(HERE, 'script.json')))
DUR = json.load(open(os.path.join(OUT, 'durations.json'))) if os.path.isfile(os.path.join(OUT, 'durations.json')) else {}
LOG = open(os.path.join(OUT, 'demo.log'), 'w')
V = App.Vector
S = {}            # shared state between scenes
timeline = []


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()


def mw():
    return Gui.getMainWindow()


# ---------------------------------------------------------------- overlay
class Overlay:
    def __init__(self):
        w = mw()
        self.cap = QtGui.QLabel(w)
        self.cap.setWordWrap(True)
        self.cap.setAlignment(QtCore.Qt.AlignCenter)
        self.cap.setStyleSheet('background: rgba(20,20,24,215); color: #ffffff; font-size: 24px; '
                               'font-family: DejaVu Sans; padding: 14px 22px; border-radius: 10px;')
        self.chap = QtGui.QLabel(w)
        self.chap.setStyleSheet('background: rgba(230,140,20,235); color: #111; font-size: 22px; font-weight: bold; '
                                'font-family: DejaVu Sans; padding: 8px 18px; border-radius: 8px;')
        self.title = QtGui.QLabel(w)
        self.title.setAlignment(QtCore.Qt.AlignCenter)
        self.title.setStyleSheet('background: rgba(18,18,22,240); color: #ffb238; font-size: 54px; font-weight: bold; '
                                 'font-family: DejaVu Sans; padding: 40px; border-radius: 18px;')
        self.toast = QtGui.QLabel(w)
        self.toast.setWordWrap(True)
        self.toast.setStyleSheet('background: rgba(255,255,255,245); color: #111; font-size: 20px; '
                                 'font-family: DejaVu Sans; padding: 14px; border: 3px solid #e68c14; border-radius: 8px;')
        for l in (self.cap, self.chap, self.title, self.toast):
            l.hide()

    def place(self):
        w = mw()
        W, H = w.width(), w.height()
        self.cap.setFixedWidth(int(W * 0.8))
        self.cap.adjustSize()
        self.cap.move(int(W * 0.1), H - self.cap.height() - 110)
        self.chap.adjustSize()
        self.chap.move(W - self.chap.width() - 30, 150)
        self.toast.setFixedWidth(560)
        self.toast.adjustSize()
        self.toast.move(W - 600, 230)
        self.title.setFixedWidth(int(W * 0.7))
        self.title.adjustSize()
        self.title.move(int(W * 0.15), int(H * 0.35))
        for l in (self.cap, self.chap, self.toast, self.title):
            l.raise_()

    def scene(self, sc):
        self.chap.setText(sc['chapter'])
        self.cap.setText(sc['caption'])
        self.chap.show()
        self.cap.show()
        self.toast.hide()
        self.place()

    def show_title(self, text):
        self.title.setText(text)
        self.title.show()
        self.place()

    def hide_title(self):
        self.title.hide()

    def say(self, text, secs=6.0):
        self.toast.setText(text)
        self.toast.show()
        self.place()
        QtCore.QTimer.singleShot(int(secs * 1000), self.toast.hide)


OV = [None]


# ---------------------------------------------------------------- helpers
def info_toast(title, msg):
    log('INFO', title, msg)
    if OV[0]:
        OV[0].say('%s\n%s' % (title, msg), 7.0)


def fake_form(values):
    """Show the real-looking dialog for 3.5 s (not modal) and return the given values."""
    import DxfCmds

    def form(title, fields):
        dlg = QtGui.QDialog(mw())
        dlg.setWindowTitle(title)
        lay = QtGui.QFormLayout(dlg)
        for (lab, kind, val, extra), v in zip(fields, values):
            if kind == 'float':
                w = QtGui.QDoubleSpinBox()
                w.setRange(-1e6, 1e6)
                w.setValue(v)
            elif kind == 'choice':
                w = QtGui.QComboBox()
                w.addItems(extra)
                w.setCurrentIndex(extra.index(v) if v in extra else 0)
            else:
                w = QtGui.QCheckBox()
                w.setChecked(bool(v))
            lay.addRow(lab, w)
        bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        lay.addRow(bb)
        dlg.setStyleSheet('font-size: 18px;')
        dlg.show()
        dlg.move(mw().width() // 2 - dlg.width() // 2, 260)
        QtCore.QTimer.singleShot(3500, dlg.close)
        return list(values)
    DxfCmds._form = form


def file_dialog_to(path):
    import DxfCmds
    DxfCmds._file_dialog = lambda save, title, start='': path


def cmd_edit():
    bar = mw().findChild(QtGui.QToolBar, 'DxfCommandLine')
    return bar.findChild(QtGui.QLineEdit, 'DxfCommandEdit') if bar else None


def type_line(text):
    """Type into the DXF command line letter by letter, then Enter. Generator."""
    ed = cmd_edit()
    if ed is None:
        log('no command line, running directly', text)
        import DxfCmds
        DxfCmds.run_text(text)
        yield 0.6
        return
    ed.setFocus()
    ed.clear()
    for ch in text:
        ed.setText(ed.text() + ch)
        yield 0.09
    yield 0.35
    ed.returnPressed.emit()
    yield 0.7


def active_cmd():
    return getattr(App, 'activeDraftCommand', None)


def finish_cmd(closed=False):
    c = active_cmd()
    if c is not None:
        try:
            c.finish(closed) if closed else c.finish()
        except TypeError:
            c.finish()
        except Exception as e:
            log('finish', e)


def fit(view=None):
    try:
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass


def view(kind):
    try:
        v = Gui.ActiveDocument.ActiveView
        getattr(v, kind)()
    except Exception as e:
        log('view', kind, e)


def select(*objs, sub=None):
    Gui.Selection.clearSelection()
    for o in objs:
        if sub:
            Gui.Selection.addSelection(o, sub)
        else:
            Gui.Selection.addSelection(o)


def show_doc(doc):
    """Bring the 3D window of doc to the front."""
    area = mw().findChild(QtGui.QMdiArea)
    if area is None:
        return
    for sw in area.subWindowList():
        t = sw.windowTitle()
        if t.startswith(doc.Label) and 'Page' not in t:
            area.setActiveSubWindow(sw)
            return


def show_page(page):
    try:
        page.ViewObject.doubleClicked()
    except Exception:
        try:
            Gui.ActiveDocument.setEdit(page)
        except Exception as e:
            log('page', e)


def close_modal():
    w = QtGui.QApplication.activeModalWidget()
    if w is not None and w.isVisible():
        log('closing modal', w.windowTitle())
        try:
            if isinstance(w, QtGui.QMessageBox):
                w.accept()
            else:
                w.reject()
        except Exception:
            w.close()


def click_ok_in_task():
    for bb in mw().findChildren(QtGui.QDialogButtonBox):
        if not bb.isVisible():
            continue
        b = bb.button(QtGui.QDialogButtonBox.Ok)
        if b is not None and b.isVisible():
            b.click()
            return True
    return False


# ---------------------------------------------------------------- scenes
def sc_intro():
    OV[0].show_title('FreeCAD Lite r19\nDXF workbench + shop tools')
    yield 1.0


def sc_install():
    OV[0].hide_title()
    import DxfCmds  # noqa
    yield 1.0


def sc_links():
    import DxfCmds
    fr = QtGui.QFrame(mw())
    fr.setStyleSheet('QFrame { background: #2b2b30; border: 2px solid #e68c14; border-radius: 6px; } '
                     'QLabel { color: #f2f2f2; font-size: 19px; padding: 5px 16px; border: none; }')
    lay = QtGui.QVBoxLayout(fr)
    lay.setSpacing(0)
    hdr = QtGui.QLabel('DXF Links')
    hdr.setStyleSheet('color: #ffb238; font-weight: bold; font-size: 20px; padding: 6px 16px; border: none;')
    lay.addWidget(hdr)
    for c in DxfCmds.LINKS:
        if c is None:
            ln = QtGui.QFrame()
            ln.setFixedHeight(1)
            ln.setStyleSheet('background: #666; border: none;')
            lay.addWidget(ln)
        else:
            try:
                lay.addWidget(QtGui.QLabel(DxfCmds._BY_NAME[c].text))
            except Exception:
                lay.addWidget(QtGui.QLabel(c))
    fr.adjustSize()
    fr.move(560, 120)
    fr.show()
    fr.raise_()
    S['menu'] = fr
    yield 7.0
    fr.hide()


def sc_new():
    Gui.runCommand('DXF_New')
    yield 2.5
    S['draw'] = App.ActiveDocument
    try:
        tree = mw().findChild(QtGui.QTreeWidget)
        if tree is not None:
            tree.expandAll()
    except Exception:
        pass
    yield 1.0


def sc_toolbar():
    tb = mw().findChild(QtGui.QToolBar, 'DXF')
    if tb is None:
        for t in mw().findChildren(QtGui.QToolBar):
            if t.windowTitle() == 'DXF':
                tb = t
    if tb is not None:
        tb.setStyleSheet('QToolBar { border: 3px solid #e68c14; }')
        S['tb'] = tb
    yield 5.0
    if tb is not None:
        tb.setStyleSheet('')


def sc_cmdline():
    for s in type_line('l'):
        yield s
    for t in ('-20,-20', '@60<0'):
        for s in type_line(t):
            yield s
    finish_cmd()
    yield 1.0
    d = S['draw']
    S['demo_line'] = d.Objects[-1]
    fit()
    yield 1.0


def sc_profile():
    d = S['draw']
    try:
        if S.get('demo_line') is not None and d.getObject(S['demo_line'].Name):
            d.removeObject(S['demo_line'].Name)
    except Exception:
        pass
    before = set(o.Name for o in d.Objects)
    for s in type_line('pl'):
        yield s
    for t in ('0,0', '@120,0', '@0,40', '@-40,0', '@0,30', '@-80,0'):
        for s in type_line(t):
            yield s
    finish_cmd(closed=True)
    d.recompute()
    yield 0.5
    new = [o for o in d.Objects if o.Name not in before and hasattr(o, 'Shape')]
    if not new:
        import Draft
        App.setActiveDocument(d.Name)
        new = [Draft.make_wire([V(0, 0, 0), V(120, 0, 0), V(120, 40, 0), V(80, 40, 0), V(80, 70, 0), V(0, 70, 0)],
                               closed=True)]
        d.recompute()
        log('profile made by script')
    S['profile'] = new[-1]
    try:
        w = S['profile']
        pts = list(w.Points)
        if len(pts) > 2 and (pts[0] - pts[-1]).Length < 1e-6:
            w.Points = pts[:-1]
        w.Closed = True
        d.recompute()
    except Exception as e:
        log('close profile', e)
    fit()
    yield 1.0


def sc_circle():
    d = S['draw']
    before = set(o.Name for o in d.Objects)
    for s in type_line('c'):
        yield s
    for t in ('30,35', '10'):
        for s in type_line(t):
            yield s
    yield 0.5
    finish_cmd()
    d.recompute()
    new = [o for o in d.Objects if o.Name not in before and hasattr(o, 'Shape')]
    if not new:
        import Draft
        App.setActiveDocument(d.Name)
        new = [Draft.make_circle(10, App.Placement(V(30, 35, 0), App.Rotation()))]
        d.recompute()
        log('circle made by script')
    S['circle'] = new[-1]
    yield 1.0


def sc_check():
    import Draft
    d = S['draw']
    App.setActiveDocument(d.Name)
    w = Draft.make_wire([V(150, 0, 0), V(200, 0, 0), V(200, 40, 0), V(155, 40, 0)])
    d.recompute()
    fit()
    yield 1.5
    select(w)
    Gui.runCommand('DXF_ProfileCheck')
    yield 6.0
    for n in ('ProfileCheck', w.Name):
        if d.getObject(n) is not None:
            d.removeObject(n)
    d.recompute()
    fit()
    yield 0.5


def sc_tosketch():
    d = S['draw']
    select(S['profile'], S['circle'])
    yield 1.5
    Gui.runCommand('DXF_ToSketch')
    yield 2.0
    sks = [o for o in d.Objects if o.TypeId == 'Sketcher::SketchObject']
    S['sketch'] = sks[-1] if sks else None
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = False
    Gui.Selection.clearSelection()
    if S['sketch'] is not None:
        S['sketch'].ViewObject.LineColor = (0.9, 0.2, 0.9)
    yield 3.0
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = True
    yield 0.5


def sc_live():
    d = S['draw']
    w = S['profile']
    yield 1.0
    pts = list(w.Points)
    for k in range(1, 5):
        p2 = [V(p.x + 5 * k, p.y, p.z) if p.x > 100 else p for p in pts]
        w.Points = p2
        d.recompute()
        yield 0.5
    d.recompute()
    fit()
    yield 2.0


def sc_hatch():
    fake_form(['Cast iron', 0.0, 45.0])
    select(S['profile'])
    yield 1.0
    Gui.runCommand('DXF_Hatch')
    yield 4.0
    S['draw'].recompute()
    Gui.Selection.clearSelection()
    yield 1.0


def sc_pattern():
    d = S['draw']
    fake_form(['Cast iron', 0.0, 3.0, 1.5, 40.0])
    for o in d.Objects:
        if o.Name.startswith('Hatch'):
            o.ViewObject.Visibility = False
    try:
        import DxfShop
        log('probe pattern objs', [(o.Name, o.TypeId, len(o.Shape.Edges), o.Shape.ShapeType) for o in (S['profile'], S['circle'])])
        f = DxfShop.make_face([S['profile'], S['circle']])
        log('probe face wires', len(f.Wires), f.Area)
        f2 = f.makeOffset2D(3.0, join=2, fill=False, openResult=False, intersection=False)
        log('probe offset', f2.ShapeType, len(f2.Faces), len(f2.Wires))
        t = App.newDocument('PatProbe')
        DxfShop.pattern([S['profile'], S['circle']], t, 'Cast iron', None, 3.0, 1.5, 40.0)
        log('probe pattern OK')
    except Exception:
        log('probe pattern FAILED', traceback.format_exc())
    try:
        App.closeDocument('PatProbe')
    except Exception:
        pass
    App.setActiveDocument(d.Name)
    show_doc(d)
    select(S['profile'], S['circle'])
    yield 1.0
    Gui.runCommand('DXF_PatternMaker')
    yield 3.5
    d.recompute()
    view('viewIsometric')
    fit()
    yield 5.0
    for o in d.Objects:
        if o.Name.startswith('PatternBlock'):
            o.ViewObject.Visibility = False
    view('viewTop')
    fit()
    yield 0.5


def sc_weight():
    fake_form(['Cast iron', 5.0, 'Plate (thickness)', 25.0])
    select(S['profile'], S['circle'])
    yield 1.0
    Gui.runCommand('DXF_CastingWeight')
    yield 7.0
    Gui.Selection.clearSelection()


def sc_face():
    d = App.newDocument('Bracket')
    S['part'] = d
    body = d.addObject('PartDesign::Body', 'Body')
    box = body.newObject('PartDesign::AdditiveBox', 'Block')
    box.Length, box.Width, box.Height = 120, 80, 20
    d.recompute()
    Gui.activateWorkbench('PartDesignWorkbench')
    try:
        Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body)
    except Exception:
        pass
    view('viewIsometric')
    fit()
    S['body'] = body
    yield 2.0
    top = None
    for i, f in enumerate(body.Shape.Faces):
        if f.normalAt(0, 0).z > 0.99:
            top = 'Face%d' % (i + 1)
    tip = body.Tip
    select(tip, sub=top)
    S['topface'] = (tip, top)
    yield 2.0
    Gui.runCommand('DXF_DrawOnFace')
    yield 2.5
    for s in type_line('rec'):
        yield s
    for t in ('-30,-20', '@60,40'):
        for s in type_line(t):
            yield s
    yield 1.5
    import DxfCmds
    try:
        DxfCmds._finish()
    except Exception as e:
        log('finish face', e)
    yield 3.0
    pads = [o for o in d.Objects if o.TypeId == 'PartDesign::Pad']
    if pads:
        pads[-1].Length = 15
        d.recompute()
    click_ok_in_task()
    yield 1.0
    if pads:
        pads[-1].Length = 15
    d.recompute()
    view('viewIsometric')
    fit()
    yield 2.0


def sc_holes():
    d = S['part']
    body = S['body']
    tip = body.Tip
    top = None
    for i, f in enumerate(tip.Shape.Faces):
        if f.normalAt(0, 0).z > 0.99 and f.BoundBox.ZMin < 25:
            top = 'Face%d' % (i + 1)
    select(tip, sub=top)
    yield 1.0
    Gui.runCommand('DXF_DrawOnFace')
    yield 2.0
    import DxfCmds
    before = set(o.Name for o in d.Objects)
    bb = tip.Shape.BoundBox
    import WorkingPlane
    wp = WorkingPlane.get_working_plane(update=False)
    for x, y in ((12, 12), (bb.XMax - 12, 12), (12, bb.YMax - 12), (bb.XMax - 12, bb.YMax - 12)):
        loc = wp.get_local_coords(V(x, y, 20))
        for s in type_line('c'):
            yield s
        for t in ('%.0f,%.0f' % (loc.x, loc.y), '4.25'):
            for s in type_line(t):
                yield s
        finish_cmd()
        yield 0.6
    d.recompute()
    circles = [o for o in d.Objects if o.Name not in before and hasattr(o, 'Shape') and o.Shape.Edges]
    if len(circles) < 4:
        import Draft
        App.setActiveDocument(d.Name)
        circles = [Draft.make_circle(4.25, App.Placement(V(x, y, 20), App.Rotation()))
                   for x, y in ((12, 12), (108, 12), (12, 68), (108, 68))]
        d.recompute()
        log('circles by script')
    DxfCmds._session.clear()
    DxfCmds._done_bar(False)
    Gui.activateWorkbench('PartDesignWorkbench')
    try:
        Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body)
    except Exception:
        pass
    fake_form([True])
    select(*circles)
    yield 1.5
    Gui.runCommand('DXF_Holes')
    yield 3.5
    for c in circles:
        if d.getObject(c.Name) is not None:
            c.ViewObject.Visibility = False
    d.recompute()
    view('viewIsometric')
    fit()
    yield 2.0


def sc_sk2dxf():
    d = S['part']
    sks = [o for o in d.Objects if o.TypeId == 'Sketcher::SketchObject' and not o.Label.startswith('Hole')]
    sk = sks[0] if sks else None
    path = os.path.join(OUT, 'pad-sketch.dxf')
    S['skdxf'] = path
    file_dialog_to(path)
    if sk is not None:
        select(sk)
        yield 1.5
        Gui.runCommand('DXF_SketchToDxf')
        OV[0].say('Saved: pad-sketch.dxf', 4.0)
    yield 3.0


def sc_dxf2sk():
    d = S['part']
    import DxfIO
    path = os.path.join(OUT, 'customer-bracket.dxf')
    try:
        DxfIO.save_dxf(S['draw'], path, [S['profile'], S['circle']])
    except Exception:
        log('save customer dxf', traceback.format_exc())
    try:
        t = App.newDocument('ImportProbe')
        DxfIO.import_as_sketch(S.get('skdxf'), t)
        log('probe pad-sketch.dxf import OK')
    except Exception:
        log('probe pad-sketch.dxf import FAILED', traceback.format_exc())
    try:
        App.closeDocument('ImportProbe')
    except Exception:
        pass
    App.setActiveDocument(d.Name)
    show_doc(d)
    file_dialog_to(path)
    Gui.Selection.clearSelection()
    yield 1.0
    before = set(o.Name for o in d.Objects)
    Gui.runCommand('DXF_ImportAsSketch')
    yield 2.0
    new = [o for o in d.Objects if o.Name not in before and o.TypeId == 'Sketcher::SketchObject']
    S['imp'] = new[-1] if new else None
    if S['imp'] is not None:
        S['imp'].Placement = App.Placement(V(160, 0, 0), App.Rotation())
        d.recompute()
        view('viewTop')
        fit()
    yield 2.0


def sc_edit():
    d = S['part']
    sk = S.get('imp')
    if sk is None:
        yield 1.0
        return
    select(sk)
    yield 1.0
    Gui.runCommand('DXF_EditInDxf')
    yield 2.5
    import DxfCmds
    import Draft
    objs = [d.getObject(n) for n in DxfCmds._session.get('objs', []) if d.getObject(n) is not None]
    for s in type_line('o'):
        yield s
    yield 1.0
    finish_cmd()
    for o in objs:
        try:
            if o.Shape.Wires and o.Shape.Wires[0].isClosed():
                Draft.offset(o, V(0, -6, 0), copy=False, delta=V(0, -6, 0))
        except Exception as e:
            log('offset', e)
    d.recompute()
    yield 2.0
    try:
        DxfCmds._finish()
    except Exception as e:
        log('finish edit', e)
    yield 1.0
    click_ok_in_task()
    d.recompute()
    view('viewTop')
    fit()
    yield 2.0


def sc_onpage():
    d = S['draw']
    show_doc(d)
    App.setActiveDocument(d.Name)
    Gui.activateWorkbench('DXFWorkbench')
    keep = [S['profile'], S['circle']]
    select(*keep)
    yield 1.0
    Gui.runCommand('DXF_OnPage')
    yield 2.0
    pages = [o for o in d.Objects if o.TypeId == 'TechDraw::DrawPage']
    if pages:
        S['page'] = pages[-1]
        show_page(pages[-1])
        yield 2.0
        try:
            Gui.SendMsgToActiveView('ViewFit')
        except Exception:
            pass
    yield 4.0


def sc_page2dxf():
    pg = S.get('page')
    if pg is not None:
        select(pg)
        yield 1.0
        Gui.runCommand('DXF_PageToDxf')
        yield 2.5
        fit()
    yield 3.0


def sc_cut():
    d = S['part']
    show_doc(d)
    App.setActiveDocument(d.Name)
    yield 0.5
    Gui.activateWorkbench('DXFWorkbench')
    import WorkingPlane
    try:
        WorkingPlane.get_working_plane().set_to_top()
    except Exception:
        pass
    view('viewTop')
    fit()
    before = set(o.Name for o in d.Objects)
    for s in type_line('pl'):
        yield s
    for t in ('-10,40', '@50,0', '@0,20', '@80,0'):
        for s in type_line(t):
            yield s
    finish_cmd()
    d.recompute()
    yield 1.0
    d.recompute()
    new = [o for o in d.Objects if o.Name not in before and hasattr(o, 'Shape') and o.Shape.Edges]
    if not new:
        import Draft
        App.setActiveDocument(d.Name)
        new = [Draft.make_wire([V(-10, 40, 30), V(40, 40, 30), V(40, 60, 30), V(130, 60, 30)])]
        d.recompute()
        log('cut line by script')
    line = new[-1]
    try:
        bad = (not line.isValid()) or line.Shape.isNull()
    except Exception:
        bad = True
    if bad:
        import Draft
        log('cut line invalid, script line')
        App.setActiveDocument(d.Name)
        line = Draft.make_wire([V(-10, 40, 30), V(40, 40, 30), V(40, 60, 30), V(130, 60, 30)])
        d.recompute()
    yield 1.0
    try:
        part = S['body'] if S['body'].isValid() else S['body'].Tip
    except Exception:
        part = [o for o in d.Objects if o.TypeId == 'PartDesign::Body'][0]
    Gui.Selection.clearSelection()
    for o in (part, line):
        try:
            Gui.Selection.addSelection(o)
        except Exception as e:
            log('select failed', e)
    yield 1.0
    Gui.runCommand('DXF_CutFromDxf')
    yield 3.0
    line.ViewObject.Visibility = False
    grp = [o for o in d.Objects if hasattr(o, 'LiteBase')]
    S['sec'] = grp[-1] if grp else None
    if S['sec'] is not None:
        try:
            import LineSection3D as LS
            LS.spread(S['sec'])
        except Exception as e:
            log('spread', e)
    d.recompute()
    view('viewIsometric')
    fit()
    yield 3.0


def sc_sec2dxf():
    g = S.get('sec')
    file_dialog_to(os.path.join(OUT, 'section.dxf'))
    if g is not None:
        select(g)
        yield 1.0
        Gui.runCommand('DXF_SectionToDxf')
        OV[0].say('Saved: section.dxf (cut face + hatch)', 4.0)
    yield 3.0


def sc_outro():
    OV[0].show_title('FreeCAD Lite r19\nThank you for watching')
    yield 1.0


SCENES = {'intro': sc_intro, 'install': sc_install, 'links': sc_links, 'new': sc_new, 'toolbar': sc_toolbar,
          'cmdline': sc_cmdline, 'profile': sc_profile, 'circle': sc_circle, 'check': sc_check,
          'tosketch': sc_tosketch, 'live': sc_live, 'hatch': sc_hatch, 'pattern': sc_pattern, 'weight': sc_weight,
          'face': sc_face, 'holes': sc_holes, 'sk2dxf': sc_sk2dxf, 'dxf2sk': sc_dxf2sk, 'edit': sc_edit,
          'onpage': sc_onpage, 'page2dxf': sc_page2dxf, 'cut': sc_cut, 'sec2dxf': sc_sec2dxf, 'outro': sc_outro}


# ---------------------------------------------------------------- engine
class Runner:
    def __init__(self):
        self.i = -1
        self.gen = None
        self.t0 = 0.0

    def next_scene(self):
        self.i += 1
        if self.i >= len(SCRIPT):
            self.end()
            return
        sc = SCRIPT[self.i]
        self.t0 = time.time()
        timeline.append({'id': sc['id'], 't': self.t0})
        log('SCENE', sc['id'], self.t0)
        OV[0].scene(sc)
        try:
            self.gen = SCENES[sc['id']]()
        except Exception:
            log(traceback.format_exc())
            self.gen = iter(())
        QtCore.QTimer.singleShot(400, self.step)

    def step(self):
        S['last'] = time.time()
        close_modal()
        try:
            w = next(self.gen)
            OV[0].place()
            QtCore.QTimer.singleShot(int(max(0.05, w) * 1000), self.step)
            return
        except StopIteration:
            pass
        except Exception:
            log('ERROR in', SCRIPT[self.i]['id'], traceback.format_exc())
        sc = SCRIPT[self.i]
        need = DUR.get(sc['id'], 6.0) + 1.0
        left = need - (time.time() - self.t0)
        QtCore.QTimer.singleShot(int(max(0.8, left) * 1000), self.next_scene)

    def end(self):
        timeline.append({'id': 'END', 't': time.time()})
        json.dump(timeline, open(os.path.join(OUT, 'timeline.json'), 'w'))
        log('DONE')
        QtCore.QTimer.singleShot(1500, lambda: os._exit(0))


def start():
    try:
        w = mw()
        w.setGeometry(0, 0, 1920, 1080)
        w.showMaximized()
        try:
            import LiteCommon as LC
            LC.info = info_toast
        except Exception:
            pass
        import DxfCmds
        DxfCmds._info = info_toast
        for dock in w.findChildren(QtGui.QDockWidget):
            if dock.objectName() in ('Report view', 'Python console', 'Selection view'):
                dock.hide()
        area = w.findChild(QtGui.QMdiArea)
        if area is not None:
            area.closeAllSubWindows()
        OV[0] = Overlay()
        closer = QtCore.QTimer(w)
        closer.timeout.connect(close_modal)
        closer.start(1500)
        S['closer'] = closer
        S['last'] = time.time()

        def dog():
            if time.time() - S['last'] > 90:
                log('WATCHDOG: stuck, ending')
                S['runner'].end()
        wd = QtCore.QTimer(w)
        wd.timeout.connect(dog)
        wd.start(5000)
        S['dog'] = wd
        open(os.path.join(OUT, 'ready'), 'w').write(str(time.time()))
        log('READY')
        S['runner'] = Runner()
        S['runner'].next_scene()
    except Exception:
        log(traceback.format_exc())
        os._exit(3)


S['runner_timer'] = QtCore.QTimer.singleShot(int(float(os.environ.get('TUT_DELAY', '12')) * 1000), start)
