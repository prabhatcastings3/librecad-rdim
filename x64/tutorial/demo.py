# FreeCAD Lite tutorial: drives the real GUI tool by tool while the screen is recorded.
# Each scene is a generator that yields: seconds to wait, ('step', k) or ('focus', what).
# Writes TUT_OUT/events.json (scene, step, focus rectangles, results) for render.py.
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
sys.path.insert(0, HERE)
import guide
OUT = os.environ.get('TUT_OUT', '/tmp/tut')
os.makedirs(OUT, exist_ok=True)
SCRIPT = guide.SCENES
_dp = os.path.join(HERE, 'voice', 'durations.json')
DUR = json.load(open(_dp)) if os.path.isfile(_dp) else {}
LOG = open(os.path.join(OUT, 'demo.log'), 'w')
V = App.Vector
S = {}            # shared state between scenes
EVENTS = []


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()


def mw():
    return Gui.getMainWindow()


def dpr():
    try:
        return QtGui.QApplication.primaryScreen().devicePixelRatio()
    except Exception:
        return 1.0


def event(kind, **kw):
    kw.update(kind=kind, t=time.time())
    EVENTS.append(kw)


def grect(w):
    """Screen rectangle of a widget in physical pixels."""
    p = w.mapToGlobal(QtCore.QPoint(0, 0))
    r = dpr()
    return [int(p.x() * r), int(p.y() * r), int(w.width() * r), int(w.height() * r)]


def union(*rs):
    rs = [r for r in rs if r]
    x0 = min(r[0] for r in rs)
    y0 = min(r[1] for r in rs)
    x1 = max(r[0] + r[2] for r in rs)
    y1 = max(r[1] + r[3] for r in rs)
    return [x0, y0, x1 - x0, y1 - y0]


def view_widget():
    area = mw().findChild(QtGui.QMdiArea)
    return area


def cmd_bar():
    return mw().findChild(QtGui.QToolBar, 'DxfCommandLine')


def focus_rect(what):
    try:
        if what == 'full':
            return grect(mw())
        if what == 'view':
            return grect(view_widget())
        if what == 'work':      # drawing area + command line
            b = cmd_bar()
            return union(grect(view_widget()), grect(b) if b is not None and b.isVisible() else None)
        if what == 'status':
            sb = mw().statusBar()
            r = grect(sb)
            return [r[0] + r[2] // 2, r[1] - 300, r[2] // 2, r[3] + 300]
        if isinstance(what, (list, tuple)):
            return list(what)
        return grect(what)
    except Exception as e:
        log('focus', what, e)
        return grect(mw())


# ---------------------------------------------------------------- pointer + highlight
class Hi(QtGui.QWidget):
    def __init__(self):
        QtGui.QWidget.__init__(self, mw())
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.box = None
        self.ring = None
        self.rr = 0
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.tick)

    def fit(self):
        self.setGeometry(0, 0, mw().width(), mw().height())
        self.raise_()

    def show_box(self, w):
        if w is None:
            self.box = None
        else:
            p = w.mapTo(mw(), QtCore.QPoint(0, 0)) if w.window() is mw() else mw().mapFromGlobal(w.mapToGlobal(QtCore.QPoint(0, 0)))
            self.box = QtCore.QRect(p.x() - 4, p.y() - 4, w.width() + 8, w.height() + 8)
        self.fit()
        self.show()
        self.update()

    def click(self, gp):
        self.ring = mw().mapFromGlobal(gp)
        self.rr = 6
        self.fit()
        self.show()
        self.timer.start(30)

    def tick(self):
        self.rr += 3
        if self.rr > 42:
            self.timer.stop()
            self.ring = None
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.box is not None:
            p.setPen(QtGui.QPen(QtGui.QColor(255, 170, 20), 4))
            p.setBrush(QtGui.QColor(255, 170, 20, 40))
            p.drawRoundedRect(self.box, 6, 6)
        if self.ring is not None:
            a = max(0, 255 - self.rr * 5)
            p.setPen(QtGui.QPen(QtGui.QColor(255, 210, 0, a), 5))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawEllipse(self.ring, self.rr, self.rr)
        p.end()


HI = [None]


def move_mouse(gp, steps=14):
    a = QtGui.QCursor.pos()
    for i in range(1, steps + 1):
        f = i / float(steps)
        f = f * f * (3 - 2 * f)
        QtGui.QCursor.setPos(int(a.x() + (gp.x() - a.x()) * f), int(a.y() + (gp.y() - a.y()) * f))
        yield 0.035


def center(w, r=None):
    if r is None:
        return w.mapToGlobal(QtCore.QPoint(w.width() // 2, w.height() // 2))
    return w.mapToGlobal(r.center())


def point_at(w, click=True, box=True):
    """Move the mouse to widget w, box it, ring a click. Generator."""
    if w is None:
        return
    if box:
        HI[0].show_box(w)
    for s in move_mouse(center(w)):
        yield s
    yield 0.25
    if click:
        HI[0].click(center(w))
    yield 0.45


def unbox():
    if HI[0]:
        HI[0].show_box(None)


def cmd_text(name):
    try:
        import DxfCmds
        for g in DxfCmds.GROUPS:
            if g[0] == name:
                return g[1]
        if name in DxfCmds._BY_NAME:
            return DxfCmds._BY_NAME[name].text
    except Exception:
        pass
    try:
        return Gui.Command.get(name).getInfo()['menuText'].replace('&', '')
    except Exception:
        return name


def find_button(text):
    """(button, action in its drop-down or None) for a command text, visible toolbars only."""
    best = None
    for b in mw().findChildren(QtGui.QToolButton):
        if not b.isVisible() or b.width() < 4:
            continue
        a = b.defaultAction()
        if (a is not None and a.text().replace('&', '') == text) or b.text().replace('&', '') == text:
            return b, None
        m = b.menu() or (a.menu() if a is not None else None)
        if m is not None and best is None:
            for x in m.actions():
                if x.text().replace('&', '') == text:
                    best = (b, x)
    return best if best else (None, None)


def links_button():
    b, _ = find_button('DXF Links')
    return b


def links_menu():
    import DxfCmds
    m = QtGui.QMenu(mw())
    acts = {}
    for c in DxfCmds.LINKS:
        if c is None:
            m.addSeparator()
            continue
        cmd = DxfCmds._BY_NAME.get(c)
        if cmd is not None:
            acts[c] = m.addAction(cmd.text)
    m.setStyleSheet('QMenu { font-size: 15px; } QMenu::item:selected { background: #e68c14; color: #111; }')
    return m, acts


def show_menu_pick(btn, menu, act):
    """Open a drop-down under btn, move to act, ring it. Generator. Leaves menu open (caller hides)."""
    menu.popup(btn.mapToGlobal(QtCore.QPoint(0, btn.height())))
    yield 0.35
    menu.setActiveAction(act)
    g = menu.actionGeometry(act)
    yield ('focus', union(grect(btn), grect(menu)))
    for s in move_mouse(menu.mapToGlobal(g.center()), 10):
        yield s
    yield 0.3
    HI[0].click(menu.mapToGlobal(g.center()))
    yield 0.6


def press(name, via_links=False, run=True):
    """Show where a command is (toolbar button or drop-down, or DXF Links), then run it. Generator."""
    text = cmd_text(name)
    if via_links:
        btn = links_button()
        if btn is not None:
            yield ('focus', grect(btn))
            for s in point_at(btn):
                yield s
            m, acts = links_menu()
            act = acts.get(name)
            if act is not None:
                for s in show_menu_pick(btn, m, act):
                    yield s
            m.hide()
            m.deleteLater()
        else:
            log('no DXF Links button')
    else:
        btn, act = find_button(text)
        if btn is None:
            log('no button for', name, text)
        else:
            yield ('focus', grect(btn))
            for s in point_at(btn):
                yield s
            if act is not None:
                m = btn.menu() or btn.defaultAction().menu()
                for s in show_menu_pick(btn, m, act):
                    yield s
                m.hide()
    unbox()
    if run:
        try:
            Gui.runCommand(name)
        except Exception as e:
            log('run', name, e)
    yield 0.4


def press_done():
    bar = mw().findChild(QtGui.QToolBar, 'DxfDoneBar')
    w = None
    if bar is not None:
        for a in bar.actions():
            if a.text() == 'Done':
                w = bar.widgetForAction(a)
    if w is not None:
        yield ('focus', union(grect(w), grect(view_widget())))
        for s in point_at(w):
            yield s
        unbox()
    import DxfCmds
    try:
        DxfCmds._finish()
    except Exception as e:
        log('finish', e)
    yield 0.5


# ---------------------------------------------------------------- helpers
class Toast(QtGui.QLabel):
    pass


TOAST = [None]


def toast(text, secs=7.0):
    t = TOAST[0]
    if t is None:
        t = QtGui.QLabel(mw())
        t.setWordWrap(True)
        t.setStyleSheet('background: rgba(255,255,255,248); color: #111; font-size: 19px; font-family: DejaVu Sans; '
                        'padding: 14px; border: 3px solid #2e9b4f; border-radius: 8px;')
        TOAST[0] = t
    t.setText(text)
    t.setFixedWidth(520)
    t.adjustSize()
    v = view_widget()
    p = v.mapTo(mw(), QtCore.QPoint(0, 0))
    t.move(p.x() + v.width() - 560, p.y() + 30)
    t.show()
    t.raise_()
    QtCore.QTimer.singleShot(int(secs * 1000), t.hide)


def info_toast(title, msg):
    log('INFO', title, msg)
    event('info', text='%s\n%s' % (title, msg))
    toast('%s\n%s' % (title, msg))


def say_result(text, secs=5.0):
    event('info', text=text)
    toast(text, secs)


def fake_form(values, secs=5.0):
    """Show the real-looking dialog for a few seconds (not modal) and return the given values."""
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
        dlg.setStyleSheet('font-size: 17px;')
        dlg.show()
        dlg.move(mw().width() // 2 - dlg.width() // 2, 220)
        S['dlg'] = dlg
        QtCore.QTimer.singleShot(int(secs * 1000), dlg.close)
        return list(values)
    DxfCmds._form = form


def dialog_focus():
    dl = S.get('dlg')
    if dl is not None and dl.isVisible():
        return ('focus', grect(dl))
    return ('focus', 'work')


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
        yield 0.12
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
def ST(k):
    return ('step', k)


def sc_intro():
    yield ('focus', 'full')
    yield 1.0


def sc_install():
    yield ('focus', 'full')
    import DxfCmds  # noqa
    yield ST(3)
    b = None
    for w in mw().findChildren(QtGui.QAbstractButton):
        if w.objectName() == 'LiteUpdate' and w.isVisible():
            b = w
    if b is not None:
        yield ('focus', 'status')
        for s in point_at(b, click=False):
            yield s
        yield 2.0
        unbox()


def sc_links():
    btn = links_button()
    yield ('focus', 'full')
    if btn is None:
        log('links: no button')
        return
    yield ('focus', union(grect(btn), [grect(btn)[0], grect(btn)[1], 700, 500]))
    for s in point_at(btn):
        yield s
    yield ST(1)
    m, acts = links_menu()
    m.popup(btn.mapToGlobal(QtCore.QPoint(0, btn.height())))
    yield 0.4
    yield ('focus', union(grect(btn), grect(m)))
    keys = [k for k in acts]
    for k in keys[:6]:
        m.setActiveAction(acts[k])
        for s in move_mouse(m.mapToGlobal(m.actionGeometry(acts[k]).center()), 6):
            yield s
        yield 0.5
    yield 2.0
    m.hide()
    unbox()


def sc_new():
    yield ('focus', 'full')
    btn, act = find_button('File')
    if btn is None:
        btn, act = find_button(cmd_text('DXF_FileTools'))
    if btn is not None:
        yield ('focus', grect(btn))
        for s in point_at(btn):
            yield s
        yield ST(1)
        m = btn.menu() or btn.defaultAction().menu()
        a = [x for x in m.actions() if x.text().replace('&', '') == 'New 2D Drawing']
        if a:
            for s in show_menu_pick(btn, m, a[0]):
                yield s
        m.hide()
        unbox()
    else:
        yield ST(1)
    Gui.runCommand('DXF_New')
    yield 2.0
    S['draw'] = App.ActiveDocument
    yield ST(2)
    yield ('focus', 'full')
    try:
        tree = mw().findChild(QtGui.QTreeWidget)
        if tree is not None:
            tree.expandAll()
    except Exception:
        pass
    yield 1.0


def sc_toolbar():
    names = [('DXF_FileTools',), ('DXF_DrawTools',), ('DXF_ModifyTools',), ('DXF_AnnotateTools',),
             ('DXF_LayerTools',), ('DXF_ToSketch', 'DXF_ProfileCheck'), ('DXF_ShopTools',), ('DXF_Links',)]
    tb = mw().findChild(QtGui.QToolBar, 'DXF')
    if tb is None:
        for t in mw().findChildren(QtGui.QToolBar):
            if t.windowTitle() == 'DXF':
                tb = t
    if tb is not None:
        r = grect(tb)
        yield ('focus', [r[0], r[1], max(r[2], 900), r[3] + 400])
    for k, grp in enumerate(names):
        if k:
            yield ST(k)
        ws = []
        for n in grp:
            b, _ = find_button(cmd_text(n))
            if b is not None:
                ws.append(b)
        if ws:
            for s in point_at(ws[0], click=False):
                yield s
            if len(ws) > 1:
                yield 0.8
                for s in point_at(ws[1], click=False):
                    yield s
    unbox()


def sc_cmdline():
    yield ('focus', 'work')
    for s in type_line('l'):
        yield s
    yield ST(1)
    for s in type_line('0,-20'):
        yield s
    yield ST(2)
    for s in type_line('@40,0'):
        yield s
    yield ST(3)
    for s in type_line('@30<30'):
        yield s
    yield ST(4)
    finish_cmd()
    S['draw'].recompute()
    S['demo_objs'] = [o for o in S['draw'].Objects if hasattr(o, 'Shape') and o.TypeId != 'App::FeaturePython']
    fit()
    yield 1.0


def sc_profile():
    d = S['draw']
    for o in S.get('demo_objs', []):
        try:
            if o.TypeId.startswith('Part::') and d.getObject(o.Name) and o.Name.startswith(('Line', 'Wire')):
                d.removeObject(o.Name)
        except Exception:
            pass
    d.recompute()
    yield ('focus', 'work')
    before = set(o.Name for o in d.Objects)
    for s in type_line('pl'):
        yield s
    yield ST(1)
    for s in type_line('0,0'):
        yield s
    yield ST(2)
    for t in ('@120,0', '@0,40'):
        for s in type_line(t):
            yield s
    yield ST(3)
    for t in ('@-40,0', '@0,30'):
        for s in type_line(t):
            yield s
    yield ST(4)
    for s in type_line('@-80,0'):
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
    yield ('focus', 'work')
    before = set(o.Name for o in d.Objects)
    for s in type_line('c'):
        yield s
    yield ST(1)
    for s in type_line('30,35'):
        yield s
    yield ST(2)
    for s in type_line('10'):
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
    yield ('focus', 'work')
    select(w)
    yield 1.0
    yield ST(1)
    for s in press('DXF_ProfileCheck'):
        yield s
    yield ('focus', 'view')
    yield ST(2)
    yield ST(3)
    yield 1.0
    for n in ('ProfileCheck', w.Name):
        if d.getObject(n) is not None:
            d.removeObject(n)
    d.recompute()
    fit()


def sc_tosketch():
    d = S['draw']
    yield ('focus', 'work')
    select(S['profile'], S['circle'])
    yield 1.0
    yield ST(1)
    for s in press('DXF_ToSketch'):
        yield s
    yield 1.0
    yield ST(2)
    yield ('focus', 'view')
    sks = [o for o in d.Objects if o.TypeId == 'Sketcher::SketchObject']
    S['sketch'] = sks[-1] if sks else None
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = False
    Gui.Selection.clearSelection()
    if S['sketch'] is not None:
        S['sketch'].ViewObject.LineColor = (0.9, 0.2, 0.9)
    yield 4.0
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = True
    yield 0.5


def sc_live():
    d = S['draw']
    w = S['profile']
    yield ('focus', 'view')
    yield 1.0
    pts = list(w.Points)
    for k in range(1, 5):
        p2 = [V(p.x + 5 * k, p.y, p.z) if p.x > 100 else p for p in pts]
        w.Points = p2
        d.recompute()
        yield 0.5
    yield ST(1)
    d.recompute()
    fit()
    yield 2.0


def sc_hatch():
    fake_form(['Cast iron', 0.0, 45.0])
    yield ('focus', 'work')
    select(S['profile'])
    yield 1.0
    yield ST(1)
    for s in press('DXF_Hatch'):
        yield s
    yield ST(2)
    yield dialog_focus()
    yield 4.0
    yield ST(3)
    yield ('focus', 'view')
    S['draw'].recompute()
    Gui.Selection.clearSelection()
    yield 1.0


def sc_pattern():
    d = S['draw']
    fake_form(['Cast iron', 0.0, 3.0, 1.5, 40.0], 6.0)
    for o in d.Objects:
        if o.Name.startswith('Hatch'):
            o.ViewObject.Visibility = False
    show_doc(d)
    yield ('focus', 'work')
    select(S['profile'], S['circle'])
    yield 1.0
    yield ST(1)
    for s in press('DXF_PatternMaker'):
        yield s
    yield ST(2)
    yield dialog_focus()
    yield 5.5
    d.recompute()
    blk = [o for o in d.Objects if o.Name.startswith('PatternBlock')]
    log('pattern objects', [o.Name for o in d.Objects if o.Name.startswith('Pattern')])
    yield ST(3)
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = False
    if S.get('sketch') is not None:
        S['sketch'].ViewObject.Visibility = False
    view('viewIsometric')
    fit()
    yield ('focus', 'view')
    yield 6.0
    for o in blk:
        o.ViewObject.Visibility = False
    for o in (S['profile'], S['circle']):
        o.ViewObject.Visibility = True
    view('viewTop')
    fit()
    yield 0.5


def sc_weight():
    fake_form(['Cast iron', 5.0, 'Plate (thickness)', 25.0])
    yield ('focus', 'work')
    select(S['profile'], S['circle'])
    yield 1.0
    yield ST(1)
    for s in press('DXF_CastingWeight'):
        yield s
    yield ST(2)
    yield dialog_focus()
    yield 5.0
    yield ST(3)
    yield ('focus', 'view')
    yield 3.0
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
    yield ('focus', 'view')
    yield 1.5
    top = None
    for i, f in enumerate(body.Shape.Faces):
        if f.normalAt(0, 0).z > 0.99:
            top = 'Face%d' % (i + 1)
    tip = body.Tip
    select(tip, sub=top)
    S['topface'] = (tip, top)
    yield 1.5
    yield ST(1)
    for s in press('DXF_DrawOnFace', via_links=True):
        yield s
    yield 2.0
    yield ST(2)
    yield ('focus', 'work')
    for s in type_line('rec'):
        yield s
    for t in ('-30,-20', '@60,40'):
        for s in type_line(t):
            yield s
    yield 1.0
    yield ST(3)
    for s in press_done():
        yield s
    yield 2.0
    yield ST(4)
    pads = [o for o in d.Objects if o.TypeId == 'PartDesign::Pad']
    if pads:
        pads[-1].Length = 15
        d.recompute()
    yield ('focus', 'full')
    yield 2.0
    click_ok_in_task()
    yield 0.5
    if pads:
        pads[-1].Length = 15
    d.recompute()
    view('viewIsometric')
    fit()
    yield ('focus', 'view')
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
    yield ('focus', 'view')
    yield 1.0
    Gui.runCommand('DXF_DrawOnFace')
    yield 2.0
    yield ('focus', 'work')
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
        yield 0.4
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
    yield ST(1)
    select(*circles)
    yield 1.5
    yield ST(2)
    for s in press('DXF_Holes', via_links=True):
        yield s
    yield ST(3)
    yield dialog_focus()
    yield 4.0
    yield ST(4)
    for c in circles:
        if d.getObject(c.Name) is not None:
            c.ViewObject.Visibility = False
    d.recompute()
    view('viewIsometric')
    fit()
    yield ('focus', 'view')
    yield 2.0


def sc_sk2dxf():
    d = S['part']
    sks = [o for o in d.Objects if o.TypeId == 'Sketcher::SketchObject' and not o.Label.startswith('Hole')]
    sk = sks[0] if sks else None
    path = os.path.join(OUT, 'pad-sketch.dxf')
    S['skdxf'] = path
    file_dialog_to(path)
    yield ('focus', 'view')
    if sk is not None:
        select(sk)
        yield 1.5
        yield ST(1)
        for s in press('DXF_SketchToDxf', via_links=True):
            yield s
        yield ST(2)
        yield ('focus', 'view')
        say_result('Saved: pad-sketch.dxf', 5.0)
    yield 2.0


def sc_dxf2sk():
    d = S['part']
    import DxfIO
    path = os.path.join(OUT, 'customer-bracket.dxf')
    try:
        DxfIO.save_dxf(S['draw'], path, [S['profile'], S['circle']])
    except Exception:
        log('save customer dxf', traceback.format_exc())
    App.setActiveDocument(d.Name)
    show_doc(d)
    file_dialog_to(path)
    Gui.Selection.clearSelection()
    yield ('focus', 'view')
    yield 1.0
    before = set(o.Name for o in d.Objects)
    for s in press('DXF_ImportAsSketch', via_links=True):
        yield s
    yield ST(1)
    say_result('File: customer-bracket.dxf', 4.0)
    yield 1.5
    yield ST(2)
    new = [o for o in d.Objects if o.Name not in before and o.TypeId == 'Sketcher::SketchObject']
    S['imp'] = new[-1] if new else None
    if S['imp'] is not None:
        S['imp'].Placement = App.Placement(V(160, 0, 0), App.Rotation())
        d.recompute()
        view('viewTop')
        fit()
    yield ('focus', 'view')
    yield 2.0


def sc_edit():
    d = S['part']
    sk = S.get('imp')
    yield ('focus', 'view')
    if sk is None:
        yield 1.0
        return
    select(sk)
    yield 1.0
    yield ST(1)
    for s in press('DXF_EditInDxf', via_links=True):
        yield s
    yield 2.0
    yield ST(2)
    yield ('focus', 'work')
    import DxfCmds
    import Draft
    objs = [d.getObject(n) for n in DxfCmds._session.get('objs', []) if d.getObject(n) is not None]
    for s in type_line('o'):
        yield s
    yield 1.0
    finish_cmd()
    for o in objs:
        try:
            if o.Shape.Wires and o.Shape.Wires[0].isClosed() and o.Shape.Edges and len(o.Shape.Edges) > 1:
                import DxfShop
                w2 = DxfShop._offset_wire(o.Shape.Wires[0], 6.0)
                if hasattr(o, 'Points') and all(e.Curve.TypeId == 'Part::GeomLine' for e in w2.Edges):
                    o.Points = [v.Point for v in w2.OrderedVertexes]
                else:
                    f = d.addObject('Part::Feature', o.Name + '_offset')
                    f.Shape = w2
                    o.ViewObject.Visibility = False
                log('offset ok', o.Name)
        except Exception as e:
            log('offset', e)
    d.recompute()
    yield 2.0
    yield ST(3)
    for s in press_done():
        yield s
    yield 1.0
    click_ok_in_task()
    d.recompute()
    view('viewTop')
    fit()
    yield ('focus', 'view')
    yield 2.0


def sc_onpage():
    d = S['draw']
    show_doc(d)
    App.setActiveDocument(d.Name)
    Gui.activateWorkbench('DXFWorkbench')
    keep = [S['profile'], S['circle']]
    yield ('focus', 'view')
    select(*keep)
    yield 1.0
    yield ST(1)
    for s in press('DXF_OnPage', via_links=True):
        yield s
    yield 1.5
    pages = [o for o in d.Objects if o.TypeId == 'TechDraw::DrawPage']
    yield ST(2)
    if pages:
        S['page'] = pages[-1]
        show_page(pages[-1])
        yield 1.5
        try:
            Gui.SendMsgToActiveView('ViewFit')
        except Exception:
            pass
    yield ('focus', 'view')
    yield 3.0


def sc_page2dxf():
    pg = S.get('page')
    yield ('focus', 'view')
    if pg is not None:
        select(pg)
        yield 1.0
        yield ST(1)
        for s in press('DXF_PageToDxf', via_links=True):
            yield s
        yield 2.0
        yield ST(2)
        fit()
        yield ('focus', 'view')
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
    yield ('focus', 'work')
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
    yield ST(1)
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
    yield 1.5
    yield ST(2)
    for s in press('DXF_CutFromDxf', via_links=True):
        yield s
    yield 2.0
    yield ST(3)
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
    yield ('focus', 'view')
    yield 3.0


def sc_sec2dxf():
    g = S.get('sec')
    file_dialog_to(os.path.join(OUT, 'section.dxf'))
    yield ('focus', 'view')
    if g is not None:
        select(g)
        yield 1.0
        yield ST(1)
        for s in press('DXF_SectionToDxf', via_links=True):
            yield s
        yield ST(2)
        say_result('Saved: section.dxf (cut face + hatch)', 5.0)
    yield 3.0


def sc_outro():
    yield ('focus', 'full')
    yield 1.0


SCENES = {'intro': sc_intro, 'install': sc_install, 'links': sc_links, 'new': sc_new, 'toolbar': sc_toolbar,
          'cmdline': sc_cmdline, 'profile': sc_profile, 'circle': sc_circle, 'check': sc_check,
          'tosketch': sc_tosketch, 'live': sc_live, 'hatch': sc_hatch, 'pattern': sc_pattern, 'weight': sc_weight,
          'face': sc_face, 'holes': sc_holes, 'sk2dxf': sc_sk2dxf, 'dxf2sk': sc_dxf2sk, 'edit': sc_edit,
          'onpage': sc_onpage, 'page2dxf': sc_page2dxf, 'cut': sc_cut, 'sec2dxf': sc_sec2dxf, 'outro': sc_outro}


# ---------------------------------------------------------------- engine
GAP = 0.35      # pause between spoken steps
HOLD = 2.0      # pause on the result at the end of each tool


class Runner:
    def __init__(self):
        self.i = -1
        self.gen = None
        self.k = 0
        self.due = 0.0

    def dur(self, k):
        return DUR.get('%s_%d' % (SCRIPT[self.i]['id'], k), 3.0)

    def start_step(self, k):
        self.k = k
        now = time.time()
        event('step', id=SCRIPT[self.i]['id'], k=k)
        self.due = now + self.dur(k) + GAP
        log('STEP', SCRIPT[self.i]['id'], k)

    def next_scene(self):
        self.i += 1
        if self.i >= len(SCRIPT):
            self.end()
            return
        sc = SCRIPT[self.i]
        event('scene', id=sc['id'])
        log('SCENE', sc['id'])
        self.start_step(0)
        try:
            self.gen = SCENES[sc['id']]()
        except Exception:
            log(traceback.format_exc())
            self.gen = iter(())
        QtCore.QTimer.singleShot(300, self.step)

    def step(self):
        S['last'] = time.time()
        close_modal()
        try:
            while True:
                w = next(self.gen)
                if isinstance(w, tuple) and w[0] == 'focus':
                    event('focus', rect=focus_rect(w[1]))
                    continue
                if isinstance(w, tuple) and w[0] == 'step':
                    k = w[1]
                    if k <= self.k:
                        continue
                    left = self.due - time.time()
                    if left > 0.02:
                        self.pending = k
                        QtCore.QTimer.singleShot(int(left * 1000), self.go_pending)
                        return
                    self.start_step(k)
                    continue
                break
            if TOAST[0] is not None and TOAST[0].isVisible():
                TOAST[0].raise_()
            if HI[0] is not None:
                HI[0].raise_()
            QtCore.QTimer.singleShot(int(max(0.03, w) * 1000), self.step)
            return
        except StopIteration:
            pass
        except Exception:
            log('ERROR in', SCRIPT[self.i]['id'], traceback.format_exc())
        self.finish_scene()

    def go_pending(self):
        self.start_step(self.pending)
        self.step()

    def finish_scene(self):
        n = len(SCRIPT[self.i]['steps'])
        left = self.due - time.time()
        if left > 0.02:
            QtCore.QTimer.singleShot(int(left * 1000), self.finish_scene)
            return
        if self.k < n - 1:          # steps the scene did not mark: play them in order
            self.start_step(self.k + 1)
            QtCore.QTimer.singleShot(int((self.due - time.time()) * 1000), self.finish_scene)
            return
        QtCore.QTimer.singleShot(int(HOLD * 1000), self.next_scene)

    def end(self):
        event('end')
        json.dump({'events': EVENTS, 'dpr': dpr()}, open(os.path.join(OUT, 'events.json'), 'w'))
        log('DONE')
        QtCore.QTimer.singleShot(1500, lambda: os._exit(0))


def start():
    try:
        w = mw()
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
        HI[0] = Hi()
        HI[0].fit()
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
        log('READY dpr', dpr())
        S['runner'] = Runner()
        S['runner'].next_scene()
    except Exception:
        log(traceback.format_exc())
        os._exit(3)


S['runner_timer'] = QtCore.QTimer.singleShot(int(float(os.environ.get('TUT_DELAY', '12')) * 1000), start)
