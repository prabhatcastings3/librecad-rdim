# -*- coding: utf-8 -*-
# Shared helpers for the Lite tools - Built by A.S.P.
# num(): works with FreeCAD 1.1.4 Quantity values (mm, deg) and plain numbers.
# log() / fail(): every error goes to a pop-up AND to user\Lite-log.txt.
import os
import math
import time
import traceback
import FreeCAD as App

LITE_VERSION = "1.1.4-r10"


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
