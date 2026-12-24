# -*- coding: utf-8 -*-
# Shared helpers for the Lite tools - Built by A.S.P.
# num(): works with FreeCAD 1.1.4 Quantity values (mm, deg) and plain numbers.
# log() / fail(): every error goes to a pop-up AND to user\Lite-log.txt.
import os
import math
import time
import traceback
import FreeCAD as App

LITE_VERSION = "1.1.4-r31"


def num(q, default=0.0):
    """Plain float from a Quantity, a float, an int or a string like '12 mm'."""
    if q is None:
        return default
    try:
        return float(q.Value)
    except Exception:
        pass
    try:
        return float(q)
    except Exception:
        pass
    try:
        return float(App.Units.Quantity(str(q)).Value)
    except Exception:
        return default


def log_path():
    base = os.environ.get("FREECAD_USER_HOME") or App.getUserAppDataDir()
    return os.path.join(base, "Lite-log.txt")


def log(msg):
    line = "%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        p = log_path()
        if os.path.exists(p) and os.path.getsize(p) > 2000000:
            os.replace(p, p + ".old")
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(line)
    except Exception:
        pass
    try:
        App.Console.PrintLog("Lite: " + line)
    except Exception:
        pass


def undo_step(doc, name, fn, *a):
    """r30: fn(*a) as one Undo step. An error aborts the step (nothing half-done, nothing left open
    to swallow the next edits) and is raised again."""
    doc.openTransaction(name)
    try:
        r = fn(*a)
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()
    return r


def mw():
    try:
        import FreeCADGui as Gui
        return Gui.getMainWindow()
    except Exception:
        return None


def info(title, text):
    log("%s: %s" % (title, text))
    try:
        from PySide import QtGui
        QtGui.QMessageBox.information(mw(), title, text)
    except Exception:
        App.Console.PrintMessage("%s: %s\n" % (title, text))


def fail(title, err, tb=None):
    """Show a clear pop-up and keep the full detail in Lite-log.txt."""
    tb = tb or traceback.format_exc()
    log("ERROR %s (Lite %s, FreeCAD %s): %s\n%s" % (title, LITE_VERSION, ".".join(App.Version()[:3]), err, tb))
    text = "%s\n\nDetails are saved in:\n%s" % (err, log_path())
    try:
        from PySide import QtGui
        QtGui.QMessageBox.warning(mw(), title, text)
    except Exception:
        App.Console.PrintError("%s: %s\n" % (title, text))


def guard(title, fn, *a, **k):
    """Run fn; any error becomes a pop-up + log line, never a silent stop."""
    try:
        return fn(*a, **k)
    except Exception as e:
        fail(title, e)
        return None


# ---------- drawing page helpers ----------

def view_xy(view):
    """Page position of a view (adds the projection group offset)."""
    bx, by = num(view.X), num(view.Y)
    for o in view.InList:
        if o.isDerivedFrom('TechDraw::DrawProjGroup'):
            bx += num(o.X)
            by += num(o.Y)
    return bx, by


def view_rot(view):
    return math.radians(num(getattr(view, 'Rotation', 0.0)))


def view_scale(view):
    return num(view.Scale, 1.0) or 1.0


def page_to_view(view, px, py):
    """Page point (mm) -> unscaled view coordinates (u right, v up), with rotation."""
    bx, by = view_xy(view)
    dx, dy = px - bx, py - by
    a = -view_rot(view)
    ca, sa = math.cos(a), math.sin(a)
    rx, ry = dx * ca - dy * sa, dx * sa + dy * ca
    s = view_scale(view)
    return rx / s, ry / s


def page_size(page):
    try:
        t = page.Template
        return num(t.Width, 420.0) or 420.0, num(t.Height, 297.0) or 297.0
    except Exception:
        return 420.0, 297.0


def view_half_size(view):
    """Rough half width / half height of a view on the page (mm)."""
    try:
        bb = None
        for e in view.getVisibleEdges():
            b = e.BoundBox
            if bb is None:
                bb = App.BoundBox(b)
            else:
                bb.add(b)
        if bb is not None:
            return bb.XLength / 2.0, bb.YLength / 2.0
    except Exception:
        pass
    d = 0.0
    for s in getattr(view, 'Source', []):
        if hasattr(s, 'Shape') and not s.Shape.isNull():
            d = max(d, s.Shape.BoundBox.DiagonalLength)
    h = d * view_scale(view) / 2.0
    return h, h


def free_spot(page, base, side, new_half=None, skip=None):
    """Find a free place for a new view beside 'base', toward 'side', inside the page."""
    W, H = page_size(page)
    bx, by = view_xy(base)
    bw, bh = view_half_size(base)
    nw, nh = new_half or (bw, bh)
    others = []
    for o in page.Views:
        try:
            if o.isDerivedFrom('TechDraw::DrawViewPart') and o.Name not in (base.Name, skip):
                ox, oy = view_xy(o)
                ow, oh = view_half_size(o)
                others.append((ox, oy, ow, oh))
        except Exception:
            pass
    others.append((bx, by, bw, bh))
    dirs = {'Right': (1, 0), 'Left': (-1, 0), 'Up': (0, 1), 'Down': (0, -1)}
    order = [side] + [s for s in ('Right', 'Down', 'Left', 'Up') if s != side]
    margin = 12.0

    def ok(x, y, inside=True):
        if inside and (x - nw < margin or x + nw > W - margin or y - nh < margin or y + nh > H - margin):
            return False
        for ox, oy, ow, oh in others:
            if abs(x - ox) < nw + ow + 8 and abs(y - oy) < nh + oh + 8:
                return False
        return True

    for s in order:
        dx, dy = dirs.get(s, (1, 0))
        for k in range(0, 30):
            gap = (bw if dx else bh) + (nw if dx else nh) + 15 + k * 10
            x, y = bx + dx * gap, by + dy * gap
            if ok(x, y):
                return x, y
    # page too small: first free place outside the sheet, so nothing overlaps
    dx, dy = dirs.get(side, (1, 0))
    for k in range(0, 200):
        gap = (bw if dx else bh) + (nw if dx else nh) + 15 + k * 10
        x, y = bx + dx * gap, by + dy * gap
        if ok(x, y, False):
            log('view placed outside the sheet: page too small for this scale')
            return x, y
    return bx + dx * 120.0, by + dy * 120.0


LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"   # no I, O, Q (ISO)


def next_letter(doc):
    used = set()
    for o in doc.Objects:
        if o.isDerivedFrom('TechDraw::DrawViewSection'):
            used.add(str(getattr(o, 'SectionSymbol', '')))
        if o.isDerivedFrom('TechDraw::DrawViewDetail'):
            used.add(str(getattr(o, 'Reference', '')))
    for c in LETTERS:
        if c not in used:
            return c
    for c in LETTERS:
        for d in LETTERS:
            if c + d not in used:
                return c + d
    return 'A'


def shapes_of(view):
    return [s.Shape for s in getattr(view, 'Source', []) if hasattr(s, 'Shape') and not s.Shape.isNull()]


# ---------------------------------------------------------------- toolbars fit in one line
# (icon px, style, font pt): biggest first; the first that fits the window width is used.
# r25: bigger buttons; Auto never goes below MIN_AUTO - buttons that do not fit go to a
# second row right under their bar (no hidden buttons behind the >> arrow).
ICON_LEVELS = ((32, 'under', 9.5), (28, 'under', 9), (26, 'under', 8.5), (24, 'under', 8),
               (22, 'under', 7.5), (20, 'under', 7), (20, 'icon', 0), (16, 'icon', 0))
TEXT_LEVELS = ((0, 'text', 10), (0, 'text', 9.5), (0, 'text', 9), (0, 'text', 8.5), (0, 'text', 8),
               (0, 'text', 7.5), (0, 'text', 7))
MIN_AUTO = 3
FIT_BARS = ('LiteToolbar', 'LiteDrawingToolbar', 'LiteSectionBar', 'Custom_Lite', 'Custom_LiteDrawing')


def pick_level(widths, avail):
    """widths[i] = bar width at level i. First level that fits, else the smallest."""
    for i, w in enumerate(widths):
        if w <= avail:
            return i
    return len(widths) - 1


def _apply_level(tb, lvl):
    from PySide import QtCore
    ic, style, pt = lvl
    if style == 'text':
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
    elif style == 'icon':
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
    else:
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
    if ic:
        tb.setIconSize(QtCore.QSize(ic, ic))
    if pt:
        tb.setStyleSheet('QToolButton { font-size: %spt; padding: 1px 2px; margin: 0px; }'
                         'QLabel, QDoubleSpinBox, QSpinBox { font-size: %spt; }' % (pt, pt))
    else:
        tb.setStyleSheet('')
    try:
        tb.layout().invalidate()
    except Exception:
        pass
    tb.updateGeometry()
    return tb.sizeHint().width()


SIZES = ('Auto', 'Large', 'Medium', 'Small', 'Icons only')
_SIZE_LEVEL = {'Large': (0, 0), 'Medium': (3, 3), 'Small': (5, 5), 'Icons only': (6, 6)}  # (icon bars, text bars)


def _prefs():
    return App.ParamGet('User parameter:BaseApp/Preferences/Mod/Lite')


def toolbar_size():
    v = _prefs().GetString('ToolbarSize', 'Auto')
    return v if v in SIZES else 'Auto'


def set_toolbar_size(v):
    _prefs().SetString('ToolbarSize', v if v in SIZES else 'Auto')


def size_level(mode, textonly):
    """Fixed level for a chosen size, or None for Auto."""
    if mode not in _SIZE_LEVEL:
        return None
    i, t = _SIZE_LEVEL[mode]
    return t if textonly else i


def _size_menu(tb):
    """Right-click a Lite bar: Auto / Large / Medium / Small / Icons only."""
    from PySide import QtGui, QtCore
    if tb.property('liteSizeMenu'):
        return
    tb.setProperty('liteSizeMenu', True)
    tb.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)

    def show(pos):
        m = QtGui.QMenu(tb)
        m.addSection('Toolbar size') if hasattr(m, 'addSection') else None
        cur = toolbar_size()
        for v in SIZES:
            a = m.addAction(v + ('  (fits the window)' if v == 'Auto' else ''))
            a.setCheckable(True)
            a.setChecked(v == cur)
            a.triggered.connect(lambda checked=False, v=v: (set_toolbar_size(v), fit_all_toolbars()))
        m.exec_(tb.mapToGlobal(pos))
    tb.customContextMenuRequested.connect(show)


_ORIG = {}
_SKIP = {}      # r30: bar name -> actions left off its rows (ASP Simple: greyed tools)


def _groups(acts):
    """Split a bar's actions at its separators: [[a, a], [sep, a, a], ...]."""
    out = [[]]
    for a in acts:
        if a.isSeparator() and out[-1]:
            out.append([a])
        else:
            out[-1].append(a)
    return [g for g in out if g]


def _more_bar(tb, k=1, make=True):
    """Extra row k (1, 2, ...) under a Lite bar (made on first need, right under row k-1)."""
    from PySide import QtGui
    win = tb.parentWidget()
    base = tb.objectName()
    name = base + '_More' + ('' if k == 1 else str(k))
    if win is None:
        return None
    for b in win.findChildren(QtGui.QToolBar, name):
        return b
    if not make:
        return None
    above = tb if k == 1 else _more_bar(tb, k - 1)
    more = QtGui.QToolBar(tb.windowTitle() + ' (more)', win)
    more.setObjectName(name)
    more.setProperty('liteMoreOf', base)
    nxt = None
    try:
        y = above.geometry().y()
        for o in win.findChildren(QtGui.QToolBar):
            if o in (above, more) or win.toolBarArea(o) != win.toolBarArea(tb) or not o.isVisible():
                continue
            if o.geometry().y() > y + 2 and (nxt is None or o.geometry().y() < nxt.geometry().y()):
                nxt = o
    except Exception:
        nxt = None
    if nxt is not None:
        win.insertToolBar(nxt, more)
        win.insertToolBarBreak(more)
        try:
            if not win.toolBarBreak(nxt):
                win.insertToolBarBreak(nxt)
        except Exception:
            pass
    else:
        win.addToolBarBreak(win.toolBarArea(tb))
        win.addToolBar(win.toolBarArea(tb), more)
    return more


def _extra_bars(tb):
    out = []
    k = 1
    while True:
        b = _more_bar(tb, k, make=False)
        if b is None:
            return out
        out.append(b)
        k += 1


def _width(tb):
    try:
        tb.layout().invalidate()
        tb.layout().activate()
    except Exception:
        pass
    tb.adjustSize()
    return tb.sizeHint().width()


def wrap_toolbar(tb, avail):
    """Keep every button visible: the bar fills its row group by group (related buttons stay
    together); the rest goes to extra rows right under it. Returns the number of extra rows."""
    orig = [a for a in orig_actions(tb) if a not in _SKIP.get(tb.objectName() or tb.windowTitle(), ())]
    extras = _extra_bars(tb)
    for b in extras:
        for a in list(b.actions()):
            b.removeAction(a)
    for a in list(tb.actions()):
        tb.removeAction(a)
    rows = [tb]
    cur = tb
    for g in _groups(orig):
        acts = list(g)
        if cur.actions() and acts and acts[0].isSeparator():
            pass
        elif not cur.actions():
            acts = [a for a in acts if not a.isSeparator()] if acts and acts[0].isSeparator() else acts
        for a in acts:
            cur.addAction(a)
        if _width(cur) <= avail or len(cur.actions()) == len(acts):
            if _width(cur) <= avail:
                continue
            # one group alone is too wide: split it button by button
            for a in acts:
                cur.removeAction(a)
            for a in acts:
                if a.isSeparator() and not cur.actions():
                    continue
                cur.addAction(a)
                if _width(cur) > avail and len([x for x in cur.actions() if not x.isSeparator()]) > 1:
                    cur.removeAction(a)
                    cur = _next_row(tb, rows)
                    if not a.isSeparator():
                        cur.addAction(a)
            continue
        # group does not fit on this row: start the next row with it
        for a in acts:
            cur.removeAction(a)
        cur = _next_row(tb, rows)
        for a in acts:
            if a.isSeparator() and not cur.actions():
                continue
            cur.addAction(a)
        if _width(cur) > avail:
            for a in acts:
                cur.removeAction(a)
            for a in acts:
                if a.isSeparator():
                    continue
                cur.addAction(a)
                if _width(cur) > avail and len(cur.actions()) > 1:
                    cur.removeAction(a)
                    cur = _next_row(tb, rows)
                    cur.addAction(a)
    used = rows[1:]
    for b in _extra_bars(tb):
        b.setVisible(b in used and bool(b.actions()))
    return len(used)


def _alive(a):
    try:
        a.isSeparator()
        return True
    except RuntimeError:
        return False


def orig_actions(tb):
    """All of a wrapped bar's actions in order. r30: actions FreeCAD deleted are dropped, and a bar
    FreeCAD filled again (workbench switch) is taken as it is now."""
    key = tb.objectName() or tb.windowTitle()
    old = _ORIG.get(key)
    cur = list(tb.actions())
    if old is None:
        orig = cur
    else:       # FreeCAD made some again (Undo's dropdown): the new one takes the old one's place
        new = [a for a in cur if a not in old]
        orig = []
        for a in old:
            if _alive(a):
                orig.append(a)
            elif new:
                orig.append(new.pop(0))
        orig += new
    _ORIG[key] = orig
    return orig


def _next_row(tb, rows):
    b = _more_bar(tb, len(rows))
    b.setToolButtonStyle(tb.toolButtonStyle())
    b.setIconSize(tb.iconSize())
    b.setStyleSheet(tb.styleSheet())
    b.show()
    rows.append(b)
    return b


def fit_toolbar(tb, avail=None):
    """Biggest buttons that fit; with Auto never below a readable size - the buttons that do not
    fit go to a second row under the bar. Right-click a bar to pick a fixed size."""
    try:
        if tb is None or not tb.isVisible():
            return None
        _size_menu(tb)
        if avail is None:
            p = tb.parentWidget()
            avail = (p.width() if p is not None else 1200) - 16
        textonly = tb.property('liteTextOnly')
        if textonly is None:
            from PySide import QtCore
            textonly = tb.toolButtonStyle() == QtCore.Qt.ToolButtonTextOnly
            tb.setProperty('liteTextOnly', bool(textonly))
        levels = TEXT_LEVELS if textonly else ICON_LEVELS
        fixed = size_level(toolbar_size(), textonly)
        if fixed is not None:
            lvl = min(fixed, len(levels) - 1)
        else:
            lvl = MIN_AUTO
            key = tb.objectName() or tb.windowTitle()
            for i in range(MIN_AUTO + 1):
                _apply_level(tb, levels[i])
                if key in _ORIG:      # measure with every button back on the bar
                    for b in _extra_bars(tb):
                        for x in list(b.actions()):
                            b.removeAction(x)
                    for x in list(tb.actions()):
                        tb.removeAction(x)
                    tb.addActions([x for x in _ORIG[key] if _alive(x)])
                w = _width(tb)
                if w <= avail:
                    lvl = i
                    break
        _apply_level(tb, levels[lvl])
        wrap_toolbar(tb, avail)
        return lvl
    except Exception as e:
        log('fit_toolbar: %s' % e)
        return None


def fit_all_toolbars(win=None):
    try:
        from PySide import QtGui
        win = win or mw()
        if win is None:
            return
        for tb in win.findChildren(QtGui.QToolBar):
            if tb.property('liteMoreOf'):
                continue
            if tb.objectName() in FIT_BARS or tb.windowTitle() in ('Lite', 'Lite Drawing', 'Lite 3D Section'):
                # r28: ASP bars are not wrapped any more (short bars + a More dropdown)
                fit_toolbar(tb, win.width() - 16)
            elif tb.objectName() == 'ASP Simple' and tb.isVisible():
                wrap_toolbar(tb, win.width() - 16)    # r30: keeps its big buttons, second row on a narrow screen
    except Exception as e:
        log('fit_all_toolbars: %s' % e)


_fit = {}


def install_toolbar_fit(win=None):
    """Re-fit the Lite bars whenever the window is resized (and once now)."""
    from PySide import QtCore
    win = win or mw()
    if win is None:
        return
    if _fit.get('f') is None:
        timer = QtCore.QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: fit_all_toolbars(win))

        class _F(QtCore.QObject):
            def eventFilter(self, obj, ev):
                if ev.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Show):
                    timer.start(200)
                return False
        f = _F(win)
        win.installEventFilter(f)
        _fit.update(f=f, t=timer)
    _fit['t'].start(200)


# ---------------------------------------------------------------- Check for Update
UPDATE_BASE = 'https://github.com/prabhatcastings3/librecad-rdim/releases/download/lite-x64-1.1.4/'


def version_key(v):
    """'1.1.4-r14' -> (1, 1, 4, 14)."""
    import re
    nums = [int(x) for x in re.findall(r'\d+', str(v))]
    return tuple(nums)


def newer(remote, local):
    return version_key(remote) > version_key(local)


def mods_root():
    """Folder that holds Mod (the FreeCAD Lite folder)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def install_zip(zpath, root=None):
    """Copy Mod/... from the add-on zip into root/Mod. Returns the number of files."""
    import zipfile
    import shutil
    root = root or mods_root()
    n = 0
    with zipfile.ZipFile(zpath) as z:
        names = [m for m in z.namelist() if m.replace('\\', '/').startswith('Mod/')]
        if not names:
            raise RuntimeError('the download is not a FreeCAD Lite add-on.')
        mods = set(m.split('/')[1] for m in names if m.count('/') >= 2)
        for md in mods:
            pc = os.path.join(root, 'Mod', md, '__pycache__')
            if os.path.isdir(pc):
                shutil.rmtree(pc, ignore_errors=True)
        for m in names:
            if m.endswith('/') or '__pycache__' in m:
                continue
            dst = os.path.join(root, *m.split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with z.open(m) as src, open(dst, 'wb') as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def _get(url, timeout=30):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'FreeCAD-Lite/' + LITE_VERSION})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def check_update(quiet=False):
    """Ask GitHub for the newest add-on; install it when you say yes. Restart FreeCAD after."""
    from PySide import QtGui
    import tempfile
    try:
        remote = _get(UPDATE_BASE + 'lite-version.txt', 20).decode('utf-8', 'ignore').strip()
    except Exception as e:
        if not quiet:
            info('Check for Update', 'Could not reach GitHub (internet?).\n%s' % e)
        log('update check: %s' % e)
        return None
    if not newer(remote, LITE_VERSION):
        if not quiet:
            info('Check for Update', 'You have the newest FreeCAD Lite (%s).' % LITE_VERSION)
        return False
    r = QtGui.QMessageBox.question(mw(), 'Check for Update',
                                   'FreeCAD Lite %s is ready (you have %s).\nDownload and install it now? (about 0.2 MB)'
                                   % (remote, LITE_VERSION))
    if r != QtGui.QMessageBox.Yes:
        return False
    try:
        data = _get(UPDATE_BASE + 'FreeCAD-Lite-Addon.zip', 120)
        tmp = os.path.join(tempfile.gettempdir(), 'FreeCAD-Lite-Addon.zip')
        with open(tmp, 'wb') as f:
            f.write(data)
        n = install_zip(tmp)
        log('update installed: %s -> %s (%d files)' % (LITE_VERSION, remote, n))
        info('Check for Update', 'FreeCAD Lite %s is installed.\nClose FreeCAD and start it again to use it.' % remote)
        return True
    except Exception as e:
        fail('Check for Update', e)
        return None
