# -*- coding: utf-8 -*-
# Shape Maker - Built by A.S.P.
# Simple steps for complex 3D parts:
#   1. Turned Profile  - half profile + axis -> turned solid, cut / add / keep common with a block or part
#   2. Taper Face      - pick faces, type an angle (draft from a base face)
#   3. Curve Blend     - pick two faces (or edges), they are joined with a round
#   4. Profile Loft    - start shape + end shape (+ more) -> solid between them
#   (5. 2 or 3 Views to 3D lives in TwoViewTo3D.py)
# Every tool keeps its values editable in the tree and shows a live preview before OK.
import math
import FreeCAD as App
from FreeCAD import Vector
import Part
import LiteCommon as LC

try:
    import FreeCADGui as Gui
except Exception:  # freecadcmd
    Gui = None

AXES = {'X axis': Vector(1, 0, 0), 'Y axis': Vector(0, 1, 0), 'Z axis': Vector(0, 0, 1)}
MODES = ('Cut from it', 'Add to it', 'Keep only common part')


class UserError(Exception):
    """A plain message for the user (no traceback)."""


# ---------------------------------------------------------------- helpers
def _shape(o):
    try:
        return o.Shape
    except Exception:
        return None


def _is_solid(o):
    s = _shape(o)
    try:
        return s is not None and not s.isNull() and len(s.Solids) > 0
    except Exception:
        return False


def _is_profile(o):
    s = _shape(o)
    try:
        return s is not None and not s.isNull() and s.Edges and not s.Solids
    except Exception:
        return False


def _closed_wires(o):
    s = _shape(o)
    ws = [w for w in s.Wires if w.isClosed()]
    if not ws:
        try:
            ws = [w for w in (Part.Wire(e) for e in Part.__sortEdges__(s.Edges)) if w.isClosed()]
        except Exception:
            ws = []
        if not ws:
            try:
                w = Part.Wire(Part.__sortEdges__(s.Edges))
                if w.isClosed():
                    ws = [w]
            except Exception:
                pass
    return ws


def _line_of(edge):
    try:
        if isinstance(edge.Curve, (Part.Line, Part.LineSegment)) or 'Line' in edge.Curve.TypeId:
            p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
            if (p1 - p0).Length > 1e-6:
                return p0, (p1 - p0).normalize()
    except Exception:
        pass
    return None


def longest_line(shape):
    best = None
    for e in shape.Edges:
        ln = _line_of(e)
        if ln and (best is None or e.Length > best[0]):
            best = (e.Length, ln)
    return best[1] if best else None


def body_of(o):
    """(body, base feature) for a PartDesign object, else (None, None)."""
    if o is None:
        return None, None
    if o.TypeId == 'PartDesign::Body':
        return o, o.Tip
    try:
        b = o.getParentGeoFeatureGroup()
        if b is not None and b.TypeId == 'PartDesign::Body':
            return b, b.Tip
    except Exception:
        pass
    return None, None


def _faces_like(src, names, dst):
    """Same faces of src (by name) found again in dst by area + centre."""
    out = []
    for n in names:
        f = src.getElement(n)
        best = None
        for i, g in enumerate(dst.Faces):
            if abs(g.Area - f.Area) > 1e-3 * max(1.0, f.Area):
                continue
            d = (g.CenterOfMass - f.CenterOfMass).Length
            if best is None or d < best[0]:
                best = (d, 'Face%d' % (i + 1))
        if best is None or best[0] > 1e-3:
            raise UserError('Face %s was not found on the last feature of the Body. Select it again on the part.' % n)
        out.append(best[1])
    return out


def _edges_like(src, names, dst):
    out = []
    for n in names:
        e = src.getElement(n)
        best = None
        for i, g in enumerate(dst.Edges):
            if abs(g.Length - e.Length) > 1e-3 * max(1.0, e.Length):
                continue
            d = (g.CenterOfMass - e.CenterOfMass).Length
            if best is None or d < best[0]:
                best = (d, 'Edge%d' % (i + 1))
        if best is None or best[0] > 1e-3:
            raise UserError('Edge %s was not found on the last feature of the Body.' % n)
        out.append(best[1])
    return out


def ensure_body(doc, o, made):
    """Body and its last feature for o. A plain part gets a new Body with o as its base."""
    b, tip = body_of(o)
    if b is not None:
        return b, tip
    b = doc.addObject('PartDesign::Body', 'Body')
    made.append(b)
    b.BaseFeature = o
    doc.recompute()
    return b, o


def hide(o):
    try:
        o.ViewObject.Visibility = False
    except Exception:
        pass


def show(o):
    try:
        o.ViewObject.Visibility = True
    except Exception:
        pass


def _check(feat, what):
    try:
        bad = 'Invalid' in feat.State or 'Error' in feat.State
    except Exception:
        bad = False
    s = _shape(feat)
    if bad or s is None or s.isNull() or not s.isValid() or not s.Solids:
        raise UserError('%s could not be made with these values.' % what)


def _boolean(doc, mode, base, tool, made, name):
    t = {'Cut from it': 'Part::Cut', 'Add to it': 'Part::Fuse', 'Keep only common part': 'Part::Common'}[mode]
    r = doc.addObject(t, name)
    made.append(r)
    r.Base = base
    r.Tool = tool
    try:
        r.Refine = True
    except Exception:
        pass
    return r


def _frame(axis):
    """Placement whose X runs along axis and Z points up as much as possible."""
    x = Vector(axis).normalize()
    up = Vector(0, 0, 1) if abs(x.z) < 0.9 else Vector(0, 1, 0)
    z = up - x * up.dot(x)
    z.normalize()
    y = z.cross(x)
    m = App.Matrix(x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, 0, 0, 0, 1)
    return App.Placement(m).Rotation


def make_body(doc, feat, made):
    b = doc.addObject('PartDesign::Body', 'Body')
    made.append(b)
    b.BaseFeature = feat
    hide(feat)
    return b


# ---------------------------------------------------------------- 1. Turned profile
def turned(doc, profile, axis='Longest straight edge', axis_obj=None, angle=360.0,
           target=None, mode='Add to it', width=0.0, below=0.0, above=0.0, body=False, made=None):
    """Revolve a half profile around an axis; combine with target or a new block.
    Returns (final feature, report lines)."""
    made = [] if made is None else made
    if profile is None or not _is_profile(profile):
        raise UserError('Select a closed half profile (sketch or DXF lines) first.')
    profile, note = fix_profile(doc, profile, made)
    ps = profile.Shape
    if axis == 'Selected line':
        if axis_obj is None:
            raise UserError('Select the axis line together with the profile, or choose another axis.')
        ln = longest_line(axis_obj.Shape)
        if ln is None:
            raise UserError('The axis must be a straight line.')
    elif axis in AXES:
        ln = (Vector(0, 0, 0), AXES[axis])
    else:
        ln = longest_line(ps)
        if ln is None:
            raise UserError('The profile has no straight edge to turn around. Pick X, Y or Z axis.')
    base, d = ln
    try:
        nrm = ps.Faces[0].normalAt(0, 0) if ps.Faces else Part.Face(_closed_wires(profile)[0]).normalAt(0, 0)
        if abs(nrm.dot(d)) > 0.01:
            raise UserError('The axis must lie in the plane of the profile.')
    except UserError:
        raise
    except Exception:
        pass
    rv = doc.addObject('Part::Revolution', 'Turned')
    made.append(rv)
    rv.Source = profile
    rv.Base = base
    rv.Axis = d
    rv.Angle = float(angle)
    rv.Solid = True
    doc.recompute()
    _check(rv, 'The turned shape')
    hide(profile)
    report = ([note] if note else []) + ['Turned solid: %.1f mm long, %.1f mm max diameter' % _turned_size(rv.Shape, base, d)]
    result = rv
    tgt = target
    if tgt is None and width > 0 and (below > 0 or above > 0):
        L0, L1 = _span(rv.Shape, base, d)
        bx = doc.addObject('Part::Box', 'Block')
        made.append(bx)
        bx.Length, bx.Width, bx.Height = L1 - L0, float(width), float(below + above)
        rot = _frame(d)
        start = base + d * L0
        bx.Placement = App.Placement(start + rot.multVec(Vector(0, -width / 2.0, -below)), rot)
        tgt = bx
        report.append('Block %.1f x %.1f x %.1f mm (%.1f below and %.1f above the axis)'
                      % (L1 - L0, width, below + above, below, above))
    if tgt is not None:
        if mode == 'Cut from it':
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedCut')
        elif mode == 'Keep only common part':
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedCommon')
        else:
            result = _boolean(doc, mode, tgt, rv, made, 'TurnedAdd')
        doc.recompute()
        _check(result, 'The %s step' % mode.lower())
        if mode != 'Add to it' and result.Shape.Volume < 1e-6:
            raise UserError('Nothing is left. Check the axis and the block size.')
        report.append('%s: volume %.0f mm3' % (mode, result.Shape.Volume))
    if body:
        make_body(doc, result, made)
        doc.recompute()
    return result, report


def _span(shape, base, d):
    vals = [(v.Point - base).dot(d) for v in shape.Vertexes]
    bb = shape.BoundBox
    for x in (bb.XMin, bb.XMax):
        for y in (bb.YMin, bb.YMax):
            for z in (bb.ZMin, bb.ZMax):
                vals.append((Vector(x, y, z) - base).dot(d))
    # bound box corners overshoot on round parts: use vertexes when present
    vv = [(v.Point - base).dot(d) for v in shape.Vertexes]
    if vv:
        return min(vv), max(vv)
    return min(vals), max(vals)


def _turned_size(shape, base, d):
    L0, L1 = _span(shape, base, d)
    r = 0.0
    for v in shape.Vertexes:
        p = v.Point - base
        r = max(r, (p - d * p.dot(d)).Length)
    return L1 - L0, 2 * r


# ---------------------------------------------------------------- 2. Taper face
def taper(doc, obj, faces, angle=5.0, neutral=None, reverse=False, made=None):
    made = [] if made is None else made
    if obj is None or not faces:
        raise UserError('Select the faces to taper on the part first (Ctrl+click for more).')
    if abs(angle) < 1e-6 or abs(angle) >= 89:
        raise UserError('Angle must be between 0.1 and 89 degrees.')
    src = obj.Shape
    for f in faces:
        if not f.startswith('Face'):
            raise UserError('Select faces only (not edges) for Taper Face.')
    b, tip = ensure_body(doc, obj, made)
    tshape = tip.Shape
    fn = faces if tip == obj else _faces_like(src, faces, tshape)
    if neutral is None:
        neutral = auto_neutral(tshape, fn)
    elif tip != obj:
        neutral = _faces_like(src, [neutral], tshape)[0]
    if neutral in fn:
        raise UserError('The base face cannot be one of the tapered faces.')
    dr = b.newObject('PartDesign::Draft', 'Taper')
    made.append(dr)
    dr.Base = (tip, fn)
    dr.NeutralPlane = (tip, [neutral])
    dr.Angle = float(abs(angle))
    dr.Reversed = bool(reverse) != (angle < 0)
    doc.recompute()
    _check(dr, 'The taper')
    return dr, ['%d face(s) tapered %.2f deg from %s' % (len(fn), abs(angle), neutral)]


def auto_neutral(shape, faces):
    """Lowest flat face that is square to the tapered faces (usually the bottom)."""
    dirs = []
    for n in faces:
        f = shape.getElement(n)
        try:
            u0, u1, v0, v1 = f.ParameterRange
            dirs.append(f.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
        except Exception:
            pass
    best = None
    for i, f in enumerate(shape.Faces):
        nm = 'Face%d' % (i + 1)
        if nm in faces:
            continue
        try:
            if 'Plane' not in f.Surface.TypeId:
                continue
            nv = f.normalAt(0, 0)
        except Exception:
            continue
        if any(abs(nv.dot(dd)) > 0.2 for dd in dirs):
            continue
        z = f.CenterOfMass.z if abs(nv.z) > 0.7 else f.CenterOfMass.dot(nv)
        score = (0 if abs(nv.z) > 0.7 else 1, z, -f.Area)
        if best is None or score < best[0]:
            best = (score, nm)
    if best is None:
        raise UserError('No flat base face found. Select one face as the base (it stays the same size).')
    return best[1]


# ---------------------------------------------------------------- 3. Curve blend
def shared_edges(shape, faces):
    if len(faces) != 2:
        return []
    a, b = shape.getElement(faces[0]), shape.getElement(faces[1])
    out = []
    for i, e in enumerate(shape.Edges):
        if any(e.isSame(x) for x in a.Edges) and any(e.isSame(x) for x in b.Edges):
            out.append('Edge%d' % (i + 1))
    return out


def max_radius(shape, edges, hi=None):
    es = [shape.getElement(n) for n in edges]
    def ok(r):
        try:
            s = shape.makeFillet(r, es)
            return s.isValid() and len(s.Solids) > 0
        except Exception:
            return False
    lo = 0.0
    hi = hi or max(1.0, min(e.Length for e in es))
    if ok(hi):
        return hi
    for _ in range(12):
        m = (lo + hi) / 2.0
        if ok(m):
            lo = m
        else:
            hi = m
    return lo


def blend(doc, obj, subs, radius=2.0, smooth=False, made=None):
    made = [] if made is None else made
    if obj is None or not subs:
        raise UserError('Select the two faces to join (or the edge between them) first.')
    src = obj.Shape
    faces = [s for s in subs if s.startswith('Face')]
    edges = [s for s in subs if s.startswith('Edge')]
    if faces:
        if len(faces) != 2:
            raise UserError('Select exactly two faces that touch.')
        edges += shared_edges(src, faces)
        if not edges:
            raise UserError('These two faces do not touch. Select two faces that meet at an edge.')
    mx = max_radius(src, edges)
    if smooth:
        radius = round(max(0.1, mx * 0.8), 2)
    if mx <= 0.05:
        raise UserError('This edge cannot be rounded (the faces meet too tightly).')
    if radius > mx + 1e-6:
        raise UserError('Radius too big. Max %.2f mm here.' % mx)
    b, tip = ensure_body(doc, obj, made)
    en = edges if tip == obj else _edges_like(src, edges, tip.Shape)
    fl = b.newObject('PartDesign::Fillet', 'Blend')
    made.append(fl)
    fl.Base = (tip, en)
    fl.Radius = float(radius)
    doc.recompute()
    _check(fl, 'The blend')
    return fl, ['%d edge(s) blended, radius %.2f mm (max %.2f mm)' % (len(en), radius, mx)]


# ---------------------------------------------------------------- 4. Profile loft
def loft(doc, profiles, ruled=False, closed=False, target=None, mode='Add to it', body=False, made=None):
    made = [] if made is None else made
    profiles = [p for p in profiles if p is not None]
    if len(profiles) < 2:
        raise UserError('Select a start shape and an end shape (2 or more closed profiles).')
    notes = []
    fixed = []
    for p in profiles:
        if not _is_profile(p):
            raise UserError('%s is not a profile (sketch or lines).' % p.Label)
        q, nt = fix_profile(doc, p, made)
        fixed.append(q)
        if nt:
            notes.append(nt)
    profiles = fixed
    lf = doc.addObject('Part::Loft', 'ProfileLoft')
    made.append(lf)
    lf.Sections = profiles
    lf.Solid = True
    lf.Ruled = bool(ruled)
    lf.Closed = bool(closed)
    doc.recompute()
    _check(lf, 'The loft')
    for p in profiles:
        hide(p)
    result = lf
    rep = notes + ['Loft through %d profiles, volume %.0f mm3' % (len(profiles), lf.Shape.Volume)]
    if target is not None:
        result = _boolean(doc, mode, target, lf, made, 'LoftResult')
        doc.recompute()
        _check(result, 'The %s step' % mode.lower())
        rep.append('%s: volume %.0f mm3' % (mode, result.Shape.Volume))
    if body:
        make_body(doc, result, made)
        doc.recompute()
    return result, rep


# ---------------------------------------------------------------- auto-fix: close small gaps
GAP_TOL = 0.5  # mm


def close_gaps(edges, tol=GAP_TOL):
    """Edges of one loop with small gaps -> closed wire. Returns (wire, number of gaps filled, biggest gap).
    Raises UserError naming the gap when it is bigger than tol."""
    edges = [e for e in edges if e.Length > 1e-9]
    if not edges:
        raise UserError('The profile has no lines.')
    left = list(edges)
    cur = left.pop(0)
    start, end = cur.Vertexes[0].Point, cur.Vertexes[-1].Point
    used, fills, big = [cur], [], 0.0
    while left:
        best = None
        for i, e in enumerate(left):
            a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
            for d, far, near in (((a - end).Length, b, a), ((b - end).Length, a, b)):
                if best is None or d < best[0]:
                    best = (d, i, near, far)
        d, i, near, far = best
        if d > tol:
            raise UserError('The profile has a gap of %.2f mm near X %.1f  Y %.1f  Z %.1f. '
                            'Gaps up to %.1f mm are closed by themselves; close this one in the sketch.'
                            % (d, end.x, end.y, end.z, tol))
        if d > 1e-7:
            fills.append(Part.LineSegment(end, near).toShape())
            big = max(big, d)
        used.append(left.pop(i))
        end = far
    d = (start - end).Length
    if d > tol:
        raise UserError('The profile is open: its ends are %.2f mm apart (X %.1f Y %.1f Z %.1f and X %.1f Y %.1f Z %.1f).'
                        % (d, start.x, start.y, start.z, end.x, end.y, end.z))
    if d > 1e-7:
        fills.append(Part.LineSegment(end, start).toShape())
        big = max(big, d)
    w = Part.Wire(Part.__sortEdges__(used + fills))
    if not w.isClosed():
        raise UserError('The profile could not be closed. Run Profile Check to find the problem.')
    return w, len(fills), big


def fix_profile(doc, profile, made, tol=GAP_TOL):
    """Profile object that is closed: the same object, or a new closed copy when small gaps were filled."""
    if _closed_wires(profile):
        return profile, ''
    w, n, big = close_gaps(profile.Shape.Edges, tol)
    o = doc.addObject('Part::Feature', 'ClosedProfile')
    made.append(o)
    try:
        o.Shape = Part.Face(w)
    except Exception:
        o.Shape = w
    o.Label = profile.Label + ' (closed)'
    hide(profile)
    doc.recompute()
    return o, 'Auto-fix: closed %d small gap(s), biggest %.2f mm' % (n, big)


# ---------------------------------------------------------------- Ribbed Block (numbers only)
RIB_DEFAULTS = (('Length', 120.0), ('Width', 60.0), ('Height', 40.0), ('Crown', 8.0), ('Grooves', 5),
                ('Pitch', 15.0), ('GrooveWidth', 6.0), ('GrooveDepth', 3.0), ('EndTaper', 10.0),
                ('Blend', 4.0), ('Chamfer', 1.0))


RUNS_ALONG = ('Length', 'Width')


def ribbed_shape(L=120.0, W=60.0, H=40.0, crown=8.0, grooves=5, pitch=15.0, gw=6.0, gd=3.0,
                 taper=10.0, blend=4.0, chamfer=1.0, along='Length'):
    """Block with a round (turned) top along its length, grooves turned around that axis,
    tapered ends, a round blend where the ends meet the top, chamfered bottom edges.
    along='Width' (r26): the round top and the grooves run along the Width instead; the block
    keeps Length along X and Width along Y."""
    if along == 'Width':
        s = ribbed_shape(W, L, H, crown, grooves, pitch, gw, gd, taper, blend, chamfer, 'Length')
        # built with x 0..W, y -L/2..L/2 -> turn 90 deg about Z -> x 0..L, y -W/2..W/2
        pl = App.Placement(Vector(float(L) / 2.0, -float(W) / 2.0, 0), App.Rotation(Vector(0, 0, 1), 90))
        s = s.copy()
        s.transformShape(pl.toMatrix(), True)   # geometry moved (placement stays free for the object)
        s.Placement = App.Placement()
        return s
    L, W, H, crown, pitch, gw, gd = map(float, (L, W, H, crown, pitch, gw, gd))
    grooves = int(grooves)
    if min(L, W, H) <= 0:
        raise UserError('Length, width and height must be more than 0.')
    if crown < 0 or crown >= H:
        raise UserError('Crown must be from 0 to less than the height (%.1f mm).' % H)
    if crown > W / 2.0:
        raise UserError('Crown can be at most half the width (%.1f mm).' % (W / 2.0))
    t = H * math.tan(math.radians(taper)) if taper > 0 else 0.0
    if taper < 0 or taper >= 80 or L - 2 * t <= 2:
        raise UserError('End taper too big for this length and height (max about %.1f deg).'
                        % math.degrees(math.atan((L / 2.0 - 1) / H)))
    y0 = -W / 2.0
    pts = [Vector(0, y0, 0), Vector(L, y0, 0), Vector(L - t, y0, H), Vector(t, y0, H), Vector(0, y0, 0)]
    s = Part.Face(Part.makePolygon(pts)).extrude(Vector(0, W, 0))
    R = None
    if crown > 1e-6:
        R = (W * W / 4.0 + crown * crown) / (2 * crown)
        cyl = Part.makeCylinder(R, L + 2, Vector(-1, 0, H - R), Vector(1, 0, 0))
        cap = Part.makeBox(L + 2, W + 2, crown + 2, Vector(-1, -W / 2.0 - 1, H - crown - 0.001))
        s = s.cut(cap.cut(cyl))
    top_z = H - crown - 1e-3
    if blend > 0:
        es = []
        for e in s.Edges:
            zs = [v.Point.z for v in e.Vertexes]
            cx = e.CenterOfMass.x
            if min(zs) >= top_z - 1e-6 and (cx < L * 0.25 or cx > L * 0.75):
                es.append(e)
        if es:
            try:
                f = s.makeFillet(blend, es)
                if not f.isValid() or not f.Solids:
                    raise ValueError
                s = f
            except Exception:
                raise UserError('Blend %.1f mm does not fit. Try a smaller blend (or 0 for none).' % blend)
    if chamfer > 0:
        es = [e for e in s.Edges if max(v.Point.z for v in e.Vertexes) < 1e-6]
        try:
            c = s.makeChamfer(chamfer, es)
            if not c.isValid() or not c.Solids:
                raise ValueError
            s = c
        except Exception:
            raise UserError('Chamfer %.1f mm does not fit. Try a smaller chamfer (or 0 for none).' % chamfer)
    if grooves > 0:
        if gw <= 0 or gd <= 0:
            raise UserError('Groove width and depth must be more than 0 (or set Grooves to 0).')
        if grooves > 1 and pitch <= gw:
            raise UserError('Pitch must be more than the groove width (%.1f mm), or the grooves join up.' % gw)
        span = (grooves - 1) * pitch + gw
        room = L - 2 * t - 2 * max(blend, 0.0)
        if span > room + 1e-6:
            raise UserError('Grooves do not fit: they need %.1f mm, the top has %.1f mm. '
                            'Use fewer grooves or a smaller pitch.' % (span, room))
        if gd >= H - crown and crown > 0 or gd >= H:
            raise UserError('Groove depth is too deep for this height.')
        if R is not None and R - gd <= W / 2.0:
            raise UserError('Grooves this deep cut right through the sides. Use a smaller depth or crown.')
        for i in range(grooves):
            x = L / 2.0 + (i - (grooves - 1) / 2.0) * pitch - gw / 2.0
            if R is not None:
                big = Part.makeCylinder(R + H + W, gw, Vector(x, 0, H - R), Vector(1, 0, 0))
                ring = big.cut(Part.makeCylinder(R - gd, gw, Vector(x, 0, H - R), Vector(1, 0, 0)))
            else:
                ring = Part.makeBox(gw, W + 2, gd + 1, Vector(x, -W / 2.0 - 1, H - gd))
            s = s.cut(ring)
    try:
        s = s.removeSplitter()
    except Exception:
        pass
    if not s.isValid() or not s.Solids:
        raise UserError('The block could not be made with these values.')
    return s


class RibbedBlock(object):
    """Part feature: every size is a property, so it stays editable in the tree."""

    def __init__(self, fp):
        fp.Proxy = self
        tips = {'Length': 'Block length (along the turned axis)', 'Width': 'Block width',
                'Height': 'Height at the top of the crown', 'Crown': 'How much the round top rises (0 = flat top)',
                'Grooves': 'Number of grooves around the axis (0 = none)', 'Pitch': 'Centre to centre of grooves',
                'GrooveWidth': 'Width of each groove', 'GrooveDepth': 'Depth of each groove',
                'EndTaper': 'Taper angle of the two ends (deg, 0 = straight)',
                'Blend': 'Round where the ends meet the top (0 = none)', 'Chamfer': 'Bottom edge chamfer (0 = none)'}
        for k, v in RIB_DEFAULTS:
            t = 'App::PropertyInteger' if k == 'Grooves' else ('App::PropertyAngle' if k == 'EndTaper' else 'App::PropertyLength')
            if k not in fp.PropertiesList:
                fp.addProperty(t, k, 'Ribbed Block', tips[k])
            setattr(fp, k, v)
        self._add_dir(fp)

    @staticmethod
    def _add_dir(fp):
        """r26 direction picker. Old files get it on open, set to Length (same shape as before)."""
        if 'RunsAlong' not in fp.PropertiesList:
            fp.addProperty('App::PropertyEnumeration', 'RunsAlong', 'Ribbed Block',
                           'Round top and grooves run along the Length (old way) or along the Width')
            fp.RunsAlong = list(RUNS_ALONG)
            fp.RunsAlong = 'Length'

    def onDocumentRestored(self, fp):
        self._add_dir(fp)

    def execute(self, fp):
        along = getattr(fp, 'RunsAlong', 'Length') or 'Length'
        s = ribbed_shape(fp.Length.Value, fp.Width.Value, fp.Height.Value, fp.Crown.Value, fp.Grooves,
                         fp.Pitch.Value, fp.GrooveWidth.Value, fp.GrooveDepth.Value, fp.EndTaper.Value,
                         fp.Blend.Value, fp.Chamfer.Value, along)
        s.Placement = fp.Placement
        fp.Shape = s

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps

    def __setstate__(self, state):
        return None


def put_in_body(doc, o, made=None, body=None):
    """r26 Auto Body: the part becomes the base feature of a PartDesign Body (the active Body when
    it is still empty, else a new one), so sketches / pockets on its faces just work - no
    'make independent copy' question. Returns the Body."""
    made = [] if made is None else made
    b0, _t = body_of(o)
    if b0 is not None:
        return b0
    if body is None:
        body = active_body(doc)
    if body is not None and (body.BaseFeature is not None or [x for x in body.Group if x.isDerivedFrom('PartDesign::Feature')]):
        body = None
    if body is None:
        body = doc.addObject('PartDesign::Body', 'Body')
        made.append(body)
    body.BaseFeature = o
    for x in body.Group:
        if x not in made:
            made.insert(made.index(body) + 1 if body in made else len(made), x)
    hide(o)
    doc.recompute()
    set_active_body(body)
    return body


def drop(doc, o):
    """Delete an object made for a preview. A Body takes its Origin (axes, planes) with it."""
    try:
        if o.Document is None:
            return
    except Exception:
        return
    org = None
    if o.TypeId == 'PartDesign::Body':
        org = getattr(o, 'Origin', None)
        try:
            o.BaseFeature = None
        except Exception:
            pass
        for x in list(o.Group):
            if org is not None and x == org:
                continue
            try:
                doc.removeObject(x.Name)
            except Exception:
                pass
    try:
        doc.removeObject(o.Name)
    except Exception:
        pass
    if org is not None:
        try:
            feats = list(org.OriginFeatures)
        except Exception:
            feats = []
        for x in feats + [org]:
            try:
                doc.removeObject(x.Name)
            except Exception:
                pass


def active_body(doc):
    """The Body that is active in the 3D view (None without GUI)."""
    if Gui is None or doc is None:
        return None
    try:
        v = Gui.getDocument(doc.Name).ActiveView
        b = v.getActiveObject('pdbody')
        if b is None or doc.getObject(b.Name) is not b:
            return None
        return b if b.Document == doc else None
    except Exception:
        return None


def set_active_body(body):
    if Gui is None or body is None:
        return
    try:
        Gui.getDocument(body.Document.Name).ActiveView.setActiveObject('pdbody', body)
    except Exception:
        pass


def ribbed_block(doc, made=None, body=False, **vals):
    """Add a Ribbed Block. vals use RIB_DEFAULTS names (+ RunsAlong 'Length' / 'Width').
    body=True puts it in a PartDesign Body as its base feature (r26 Auto Body)."""
    made = [] if made is None else made
    known = dict(RIB_DEFAULTS)
    along = vals.pop('RunsAlong', 'Length') or 'Length'
    if along not in RUNS_ALONG:
        raise UserError('Runs along must be Length or Width.')
    for k in vals:
        if k not in known:
            raise UserError('Unknown size %s' % k)
    v = dict(known)
    v.update(vals)
    # check first so the user sees a plain message
    ribbed_shape(v['Length'], v['Width'], v['Height'], v['Crown'], v['Grooves'], v['Pitch'], v['GrooveWidth'],
                 v['GrooveDepth'], v['EndTaper'], v['Blend'], v['Chamfer'], along)
    o = doc.addObject('Part::FeaturePython', 'RibbedBlock')
    made.append(o)
    RibbedBlock(o)
    try:
        o.ViewObject.Proxy = 0
    except Exception:
        pass
    for k, x in v.items():
        setattr(o, k, int(x) if k == 'Grooves' else float(x))
    o.RunsAlong = along
    doc.recompute()
    _check(o, 'The ribbed block')
    if body:
        put_in_body(doc, o, made)
    try:
        bb = o.Shape.optimalBoundingBox()
    except Exception:
        bb = o.Shape.BoundBox
    return o, ['Ribbed block %.0f x %.0f x %.0f mm, %d groove(s), volume %.0f mm3'
               % (bb.XLength, bb.YLength, bb.ZLength, int(v['Grooves']), o.Shape.Volume)]


# ---------------------------------------------------------------- presets
_PRESET_ROOT = 'User parameter:BaseApp/Preferences/Mod/LiteShapeMaker/'


def _pgrp(tool):
    return App.ParamGet(_PRESET_ROOT + tool.replace(' ', ''))


def list_presets(tool):
    try:
        return sorted(_pgrp(tool).GetStrings())
    except Exception:
        return []


def save_preset(tool, name, values):
    import json
    name = (name or '').strip()
    if not name:
        raise UserError('Give the preset a name.')
    _pgrp(tool).SetString(name, json.dumps(values))
    return name


def load_preset(tool, name):
    import json
    s = _pgrp(tool).GetString(name, '')
    return json.loads(s) if s else {}


def delete_preset(tool, name):
    _pgrp(tool).RemString(name)


# ================================================================ GUI
def _sel():
    """[(object, [sub names])] from the 3D selection. A picked Body counts as its last feature's shape."""
    out = []
    if Gui is None:
        return out
    for s in Gui.Selection.getSelectionEx():
        subs = [n.split('.')[-1] for n in s.SubElementNames]
        out.append((s.Object, [x for x in subs if x]))
    return out


PICKS = {
    'profile': ('Click the closed half profile (sketch or lines)', lambda o, s: _is_profile(o)),
    'profiles': ('Click the shapes in order: start, (middle), end. Press Done when finished', lambda o, s: _is_profile(o)),
    'line': ('Click the axis line', lambda o, s: _is_profile(o) and longest_line(o.Shape) is not None),
    'solid': ('Click the part or block', lambda o, s: _is_solid(o)),
    'faces': ('Click the faces on the part. Press Done when finished', lambda o, s: _is_solid(o) and any(x.startswith('Face') for x in s)),
    'face': ('Click one face on the part', lambda o, s: _is_solid(o) and any(x.startswith('Face') for x in s)),
    'join': ('Click the two faces to join, or the edge between them. Press Done when finished',
             lambda o, s: _is_solid(o) and bool(s)),
}
# r26 ASP Model picks
PICKS.update({
    'edge': ('Click one edge (or a line / sketch)', lambda o, s: bool(_shape(o) is not None and _shape(o).Edges)),
    'edges': ('Click the edges. Press Done when finished', lambda o, s: _is_solid(o) and any(x.startswith('Edge') for x in s)),
    'object': ('Click the part, body or sketch', lambda o, s: _shape(o) is not None and not _shape(o).isNull()),
    'objects': ('Click the parts / curves in order. Press Done when finished',
                lambda o, s: _shape(o) is not None and not _shape(o).isNull()),
})
MULTI = ('profiles', 'faces', 'join', 'edges', 'objects')

_OPEN = []  # keep open dialogs alive


class _Form(object):
    """Dialog with numbered steps: Pick buttons for things in 3D, number fields, presets,
    live preview, plain status line. It does not block the 3D view, so you can click while it is open."""

    def __init__(self, title, intro, fields, build, tool=None):
        from PySide import QtGui, QtCore
        self.QtGui, self.QtCore = QtGui, QtCore
        self.doc = App.ActiveDocument
        self.build = build
        self.tool = tool or title
        self.made, self.hidden, self.report = [], [], []
        self.picking = None
        self.d = QtGui.QDialog(LC.mw())
        self.d.setWindowTitle(title)
        self.d.setMinimumWidth(460)
        self.d.setModal(False)
        try:
            self.d.setWindowFlags(self.d.windowFlags() | QtCore.Qt.Tool)
        except Exception:
            pass
        lay = QtGui.QVBoxLayout(self.d)
        lb = QtGui.QLabel(intro)
        lb.setWordWrap(True)
        lay.addWidget(lb)
        # presets
        pr = QtGui.QHBoxLayout()
        pr.addWidget(QtGui.QLabel('Preset:'))
        self.pcombo = QtGui.QComboBox()
        self.pcombo.addItem('(none)')
        self.pcombo.addItems(list_presets(self.tool))
        self.pcombo.activated.connect(self.use_preset)
        pr.addWidget(self.pcombo, 1)
        b1 = QtGui.QPushButton('Save')
        b1.setToolTip('Save these numbers as a named preset')
        b1.clicked.connect(self.save_preset)
        b2 = QtGui.QPushButton('Delete')
        b2.clicked.connect(self.del_preset)
        pr.addWidget(b1)
        pr.addWidget(b2)
        lay.addLayout(pr)
        g = QtGui.QFormLayout()
        self.w, self.picks, self.pbtn, self.plabel = {}, {}, {}, {}
        step = 0
        for key, label, kind, default, extra in fields:
            if kind == 'pick':
                step += 1
                row = QtGui.QHBoxLayout()
                lab = QtGui.QLabel('')
                lab.setWordWrap(True)
                btn = QtGui.QPushButton('Pick')
                btn.setCheckable(True)
                btn.setMinimumWidth(70)
                btn.toggled.connect(lambda on, k=key: self.pick(k, on))
                clr = QtGui.QPushButton('Clear')
                clr.clicked.connect(lambda checked=False, k=key: self.set_pick(k, []))
                row.addWidget(lab, 1)
                row.addWidget(btn)
                row.addWidget(clr)
                ww = QtGui.QWidget()
                ww.setLayout(row)
                row.setContentsMargins(0, 0, 0, 0)
                g.addRow('%d. %s' % (step, label), ww)
                self.picks[key] = (extra, list(default or []))
                self.pbtn[key], self.plabel[key] = btn, lab
                self._show_pick(key)
                continue
            if kind == 'num':
                w = QtGui.QDoubleSpinBox()
                lo, hi, stp, suf = extra
                w.setRange(lo, hi)
                w.setDecimals(0 if stp >= 1 and suf == '' else 2)
                w.setSingleStep(stp)
                w.setSuffix(suf)
                w.setValue(default)
                w.valueChanged.connect(self.later)
            elif kind == 'text':
                w = QtGui.QLineEdit(str(default))
                if extra:
                    w.setPlaceholderText(str(extra))
                w.textChanged.connect(self.later)
            elif kind == 'choice':
                w = QtGui.QComboBox()
                w.addItems(list(extra))
                if default in extra:
                    w.setCurrentIndex(list(extra).index(default))
                w.currentIndexChanged.connect(self.later)
            else:
                w = QtGui.QCheckBox()
                w.setChecked(bool(default))
                w.toggled.connect(self.later)
            g.addRow(label, w)
            self.w[key] = w
        lay.addLayout(g)
        self.status = QtGui.QLabel('')
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(40)
        lay.addWidget(self.status)
        bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        self.d.rejected.connect(self.reject)
        self.ok = bb.button(QtGui.QDialogButtonBox.Ok)
        lay.addWidget(bb)
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.preview)
        self.poll = QtCore.QTimer()
        self.poll.timeout.connect(self.read_pick)
        self.done = False

    # ---- picks
    def _show_pick(self, key):
        kind, items = self.picks[key]
        if not items:
            txt = '<i>nothing yet - press Pick</i>'
        else:
            txt = ', '.join('%s%s' % (o.Label, (' (' + ', '.join(s) + ')') if s and kind in ('faces', 'face', 'join', 'edge', 'edges') else '')
                            for o, s in items)
        self.plabel[key].setText(txt)

    def set_pick(self, key, items):
        self.picks[key] = (self.picks[key][0], items)
        self._show_pick(key)
        self.later()

    def pick(self, key, on):
        if on:
            for k, b in self.pbtn.items():
                if k != key and b.isChecked():
                    b.setChecked(False)
            self.picking = key
            kind = self.picks[key][0]
            self.pbtn[key].setText('Done' if kind in MULTI else 'Pick')
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            if kind in MULTI:
                self.picks[key] = (kind, [])
                self._show_pick(key)
            self.say(PICKS[kind][0] + ' in the 3D view.', 'blue')
            self.poll.start(250)
        else:
            if self.picking == key:
                self.picking = None
                self.poll.stop()
            self.pbtn[key].setText('Pick')
            self.later()

    def read_pick(self):
        key = self.picking
        if key is None:
            return
        kind = self.picks[key][0]
        test = PICKS[kind][1]
        got = [(o, s) for o, s in _sel() if o not in self.made and test(o, s)]
        if not got:
            return
        if kind in MULTI:
            if kind in ('profiles', 'objects'):
                cur = list(self.picks[key][1])
                for o, s in got:
                    if o not in [x[0] for x in cur]:
                        cur.append((o, []))
                items = cur
            else:
                o = got[0][0]
                subs = []
                for oo, s in got:
                    if oo == o:
                        subs += [x for x in s if x not in subs]
                if kind == 'faces':
                    subs = [x for x in subs if x.startswith('Face')]
                if kind == 'edges':
                    subs = [x for x in subs if x.startswith('Edge')]
                items = [(o, subs)]
            if items != self.picks[key][1]:
                self.picks[key] = (kind, items)
                self._show_pick(key)
        else:
            o, s = got[-1]
            if kind == 'face':
                s = [x for x in s if x.startswith('Face')][:1]
            if kind == 'edge':
                s = [x for x in s if x.startswith('Edge')][:1]
            self.picks[key] = (kind, [(o, s)])
            self._show_pick(key)
            self.pbtn[key].setChecked(False)

    def picked(self, key):
        return self.picks[key][1]

    # ---- values / presets
    def vals(self):
        out = {}
        for k, w in self.w.items():
            if isinstance(w, self.QtGui.QDoubleSpinBox):
                out[k] = w.value()
            elif isinstance(w, self.QtGui.QComboBox):
                out[k] = w.currentText()
            elif isinstance(w, self.QtGui.QLineEdit):
                out[k] = w.text()
            else:
                out[k] = w.isChecked()
        for k in self.picks:
            out[k] = self.picked(k)
        return out

    def set_vals(self, v):
        for k, x in v.items():
            w = self.w.get(k)
            if w is None:
                continue
            if isinstance(w, self.QtGui.QDoubleSpinBox):
                w.setValue(float(x))
            elif isinstance(w, self.QtGui.QComboBox):
                i = w.findText(str(x))
                if i >= 0:
                    w.setCurrentIndex(i)
            elif isinstance(w, self.QtGui.QLineEdit):
                w.setText(str(x))
            else:
                w.setChecked(bool(x))
        self.later()

    def use_preset(self, i):
        if i > 0:
            self.set_vals(load_preset(self.tool, self.pcombo.itemText(i)))

    def save_preset(self):
        name, ok = self.QtGui.QInputDialog.getText(self.d, 'Save preset', 'Preset name (for example Rib block 120):')
        if not ok:
            return
        try:
            v = dict((k, x) for k, x in self.vals().items() if k not in self.picks)
            n = save_preset(self.tool, name, v)
        except UserError as e:
            self.say(str(e), 'red')
            return
        if self.pcombo.findText(n) < 0:
            self.pcombo.addItem(n)
        self.pcombo.setCurrentIndex(self.pcombo.findText(n))
        self.say('Preset "%s" saved.' % n, 'green')

    def del_preset(self):
        i = self.pcombo.currentIndex()
        if i > 0:
            delete_preset(self.tool, self.pcombo.itemText(i))
            self.pcombo.removeItem(i)
            self.pcombo.setCurrentIndex(0)

    # ---- preview
    def say(self, text, colour):
        c = {'green': '#2e7d32', 'red': '#c62828', 'blue': '#1565c0'}[colour]
        self.status.setStyleSheet('color: %s; font-weight: bold;' % c)
        self.status.setText(text)

    def later(self, *a):
        self.timer.start(350)

    def clear(self):
        for o in reversed(self.made):
            drop(self.doc, o)
        self.made = []
        for o in self.hidden:
            show(o)
        self.hidden = []
        self.doc.recompute()

    def preview(self):
        if self.picking is not None or self.done:     # r30: a late timer never rebuilds an accepted result
            return
        if getattr(self, '_busy', False):
            # a recompute let the timer fire again: try once this one is done
            self.later()
            return
        self._busy = True
        try:
            self._preview()
        finally:
            self._busy = False

    def _preview(self):
        self.clear()
        vis = [o for o in self.doc.Objects if getattr(getattr(o, 'ViewObject', None), 'Visibility', False)]
        try:
            res, rep = self.build(self.vals(), self.made)
            self.say('Preview OK. ' + ' | '.join(rep), 'green')
            self.ok.setEnabled(True)
            self.report = rep
        except UserError as e:
            self.say(str(e), 'red')
            self.ok.setEnabled(False)
        except Exception as e:
            import traceback
            LC.log('Shape Maker: %s\n%s' % (e, traceback.format_exc()))
            self.say('Could not make it with these values (%s). Try other values.' % e, 'red')
            self.ok.setEnabled(False)
        self.hidden = [o for o in vis if not getattr(o.ViewObject, 'Visibility', True)]

    def accept(self):
        if self.done:
            return
        if self.picking is not None:
            self.pbtn[self.picking].setChecked(False)
        # r30: the preview was made outside Undo; take it out and make the result again as one Undo step
        self.timer.stop()
        self.clear()
        self.doc.openTransaction(self.d.windowTitle())
        try:
            self.preview()
        except Exception:
            self.doc.abortTransaction()
            raise
        if not self.ok.isEnabled():
            self.doc.abortTransaction()
            self.made = []
            return
        self.done = True
        self.poll.stop()
        for a in list(_ARROWS):
            if a in self.made:
                self.made.remove(a)
        drop_arrows(self.doc)
        self.doc.recompute()
        self.doc.commitTransaction()
        try:
            Gui.Selection.clearSelection()
        except Exception:
            pass
        LC.log('%s: %s' % (self.d.windowTitle(), ' | '.join(self.report)))
        self.d.hide()
        self._forget()

    def reject(self):
        if self.done:
            return
        self.done = True
        self.poll.stop()
        self.clear()
        self.d.hide()
        self._forget()

    def _forget(self):
        if self in _OPEN:
            _OPEN.remove(self)

    def run(self):
        _OPEN.append(self)
        self.d.show()
        # start at the first empty pick, so the user is told what to click
        for k in self.pbtn:
            if not self.picked(k) and k not in getattr(self, 'optional', ()):
                self.pbtn[k].setChecked(True)
                return True
        self.preview()
        return True


def _need(v, key, what):
    if not v[key]:
        raise UserError('Press Pick next to %s and click it in the 3D view.' % what)
    return v[key]


def run_turned():
    if App.ActiveDocument is None:
        raise UserError('Open or make a part first.')
    sel = _sel()
    prof = [(o, []) for o, s in sel if _is_profile(o) and _closed_wires(o)][:1]
    lines = [(o, []) for o, s in sel if _is_profile(o) and not _closed_wires(o)][:1]
    solids = [(o, []) for o, s in sel if _is_solid(o)][:1]
    fields = [('prof', 'Half profile', 'pick', prof, 'profile'),
              ('axisl', 'Axis line (optional)', 'pick', lines, 'line'),
              ('tgt', 'Part (optional)', 'pick', solids, 'solid'),
              ('axis', 'Turn around', 'choice', 'Selected line' if lines else 'Longest straight edge',
               ('Longest straight edge', 'Selected line', 'X axis', 'Y axis', 'Z axis')),
              ('angle', 'Angle', 'num', 360.0, (1, 360, 15, ' deg')),
              ('mode', 'With the part / block', 'choice', 'Add to it', MODES),
              ('width', 'No part? New block width (0 = none)', 'num', 0.0, (0, 10000, 1, ' mm')),
              ('below', 'Block below axis', 'num', 0.0, (0, 10000, 1, ' mm')),
              ('above', 'Block above axis', 'num', 0.0, (0, 10000, 1, ' mm')),
              ('body', 'Make editable Body', 'check', True, None)]

    def build(v, made):
        p = _need(v, 'prof', 'Half profile')[0][0]
        ax = v['axisl'][0][0] if v['axisl'] else None
        axis = v['axis']
        if ax is not None and axis == 'Longest straight edge':
            axis = 'Selected line'
        tgt = v['tgt'][0][0] if v['tgt'] else None
        return turned(App.ActiveDocument, p, axis, ax, v['angle'], tgt, v['mode'],
                      v['width'], v['below'], v['above'], v['body'], made)
    f = _Form('Turned Profile', 'Turns a half profile around a straight line. Small gaps in the profile are '
              'closed by themselves. No part picked? Give a block size, or leave 0 for just the turned shape.',
              fields, build)
    f.optional = ('axisl', 'tgt')
    f.run()


def run_taper():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = [(o, [x for x in s if x.startswith('Face')]) for o, s in _sel() if _is_solid(o)]
    sel = [x for x in sel if x[1]][:1]
    fields = [('faces', 'Faces to taper', 'pick', sel, 'faces'),
              ('base', 'Base face (optional, else bottom)', 'pick', [], 'face'),
              ('angle', 'Taper angle', 'num', 5.0, (0.1, 89, 0.5, ' deg')),
              ('rev', 'Taper the other way', 'check', False, None)]

    def build(v, made):
        obj, faces = _need(v, 'faces', 'Faces to taper')[0]
        nb = None
        if v['base']:
            if v['base'][0][0] != obj:
                raise UserError('The base face must be on the same part.')
            nb = v['base'][0][1][0]
        return taper(App.ActiveDocument, obj, faces, v['angle'], nb, v['rev'], made)
    f = _Form('Taper Face', 'Tilts faces by an angle. The base face keeps its size; the bottom face is used '
              'unless you pick one. Wrong way? Tick "Taper the other way".', fields, build)
    f.optional = ('base',)
    f.run()


def run_blend():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = [(o, s) for o, s in _sel() if _is_solid(o) and s][:1]
    fields = [('join', 'Two faces or the edge', 'pick', sel, 'join'),
              ('smooth', 'Safe size (largest that fits x 0.8)', 'check', True, None),
              ('r', 'Or your radius (untick above)', 'num', 2.0, (0.05, 1000, 0.5, ' mm'))]

    def build(v, made):
        obj, subs = _need(v, 'join', 'Two faces or the edge')[0]
        return blend(App.ActiveDocument, obj, subs, v['r'], v['smooth'], made)
    _Form('Curve Blend', 'Joins two faces with a round. The safe size is worked out for you; the status line '
          'shows the largest radius that fits.', fields, build).run()


def run_loft():
    if App.ActiveDocument is None:
        raise UserError('Open a part first.')
    sel = _sel()
    prof = [(o, []) for o, s in sel if _is_profile(o)]
    solids = [(o, []) for o, s in sel if _is_solid(o)][:1]
    fields = [('prof', 'Shapes in order', 'pick', prof if len(prof) > 1 else [], 'profiles'),
              ('tgt', 'Part (optional)', 'pick', solids, 'solid'),
              ('ruled', 'Straight sides (ruled)', 'check', False, None),
              ('mode', 'With the part', 'choice', 'Add to it', MODES),
              ('body', 'Make editable Body', 'check', True, None)]

    def build(v, made):
        ps = [o for o, s in v['prof']]
        if len(ps) < 2:
            raise UserError('Press Pick (Done) next to Shapes in order and click the start shape and the end shape.')
        tgt = v['tgt'][0][0] if v['tgt'] else None
        return loft(App.ActiveDocument, ps, v['ruled'], False, tgt, v['mode'], v['body'] and tgt is None, made)
    f = _Form('Profile Loft', 'Solid through 2 or more shapes, in the order you click them. '
              'Small gaps in the shapes are closed by themselves.', fields, build)
    f.optional = ('tgt',)
    f.run()


def run_ribbed():
    if App.ActiveDocument is None:
        App.newDocument('Part')
    d = dict(RIB_DEFAULTS)
    fields = [('Length', 'Length', 'num', d['Length'], (1, 10000, 5, ' mm')),
              ('Width', 'Width', 'num', d['Width'], (1, 10000, 5, ' mm')),
              ('Height', 'Height (top of crown)', 'num', d['Height'], (1, 10000, 1, ' mm')),
              ('Crown', 'Round top rise (0 = flat)', 'num', d['Crown'], (0, 5000, 0.5, ' mm')),
              ('Grooves', 'Number of grooves', 'num', d['Grooves'], (0, 200, 1, '')),
              ('Pitch', 'Groove pitch (centre to centre)', 'num', d['Pitch'], (0.1, 10000, 1, ' mm')),
              ('GrooveWidth', 'Groove width', 'num', d['GrooveWidth'], (0, 10000, 0.5, ' mm')),
              ('GrooveDepth', 'Groove depth', 'num', d['GrooveDepth'], (0, 10000, 0.5, ' mm')),
              ('EndTaper', 'End taper angle (0 = straight)', 'num', d['EndTaper'], (0, 79, 1, ' deg')),
              ('Blend', 'Blend, end to top (0 = none)', 'num', d['Blend'], (0, 1000, 0.5, ' mm')),
              ('Chamfer', 'Bottom chamfer (0 = none)', 'num', d['Chamfer'], (0, 1000, 0.5, ' mm')),
              ('RunsAlong', 'Round top and grooves run along', 'choice', 'Length', RUNS_ALONG),
              ('body', 'Put in a Body (sketch / pocket on its faces)', 'check', True, None)]

    def build(v, made):
        vv = dict((k, v[k]) for k, x in RIB_DEFAULTS)
        vv['Grooves'] = int(round(vv['Grooves']))
        vv['RunsAlong'] = v.get('RunsAlong', 'Length')
        res = ribbed_block(App.ActiveDocument, made, body=v.get('body', True), **vv)
        _dir_arrow(App.ActiveDocument, vv, made)
        return res

    def fit(*a):
        try:
            Gui.SendMsgToActiveView('ViewFit')
        except Exception:
            pass
    f = _Form('Ribbed Block', 'Type the sizes; the part is drawn as you type. No sketch needed. '
              'Every size stays editable later in the tree (Ribbed Block properties).', fields, build)
    f.run()
    fit()


def arrow_shape(L, W, H, along='Length'):
    """Flat arrow above the block showing which way the round top and grooves run (preview only)."""
    L, W, H = float(L), float(W), float(H)
    if along == 'Width':
        a, b, c = W, L, Vector(L / 2.0, 0, H + 5)
        d, s = Vector(0, 1, 0), Vector(1, 0, 0)
    else:
        a, b, c = L, W, Vector(L / 2.0, 0, H + 5)
        d, s = Vector(1, 0, 0), Vector(0, 1, 0)
    ln, hw = a * 0.8, max(2.0, b * 0.08)
    p0 = c - d * (ln / 2.0)
    pts = [p0 - s * (hw / 2), p0 + d * (ln * 0.75) - s * (hw / 2), p0 + d * (ln * 0.75) - s * hw * 1.5,
           p0 + d * ln, p0 + d * (ln * 0.75) + s * hw * 1.5, p0 + d * (ln * 0.75) + s * (hw / 2), p0 + s * (hw / 2)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def _dir_arrow(doc, vv, made):
    """Amber preview arrow: 'curve and grooves run this way'. Removed with the preview / on OK."""
    try:
        a = doc.addObject('Part::Feature', 'RunsAlongArrow')
        a.Shape = arrow_shape(vv['Length'], vv['Width'], vv['Height'], vv.get('RunsAlong', 'Length'))
        made.append(a)
        try:
            a.ViewObject.ShapeColor = (0.96, 0.65, 0.14)
            a.ViewObject.Transparency = 20
        except Exception:
            pass
        _ARROWS.append(a)
    except Exception as e:
        LC.log('arrow: %s' % e)


_ARROWS = []


def drop_arrows(doc):
    for a in list(_ARROWS):
        try:
            if a.Document == doc:
                doc.removeObject(a.Name)
        except Exception:
            pass
        _ARROWS.remove(a)


TOOLS = (
    ('Part_LiteRibbed', 'Ribbed Block', 'Type sizes only, no sketch: block, round top, grooves, tapered ends, blend, chamfer',
     'shapemaker.svg'),
    ('Part_LiteTurned', 'Turned Profile', 'Half profile turned around a line: grooves, ribs, round tops', 'Part_Revolve'),
    ('Part_LiteTaper', 'Taper Face', 'Tilt faces by an angle', 'PartDesign_Draft'),
    ('Part_LiteBlend', 'Curve Blend', 'Round join between two faces, safe size worked out', 'PartDesign_Fillet'),
    ('Part_LiteLoft', 'Profile Loft', 'Solid from a start shape to an end shape', 'Part_Loft'),
    ('Part_LiteTwoView', '2 or 3 Views to 3D', 'Front, top and side views (PDF, DXF or sketches) to a solid', 'twoview.svg'),
)


def _icon(name):
    from PySide import QtGui
    import os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
    if name.endswith('.svg') and os.path.isfile(p):
        return QtGui.QIcon(p)
    try:
        ic = Gui.getIcon(name)
        if ic is not None and not ic.isNull():
            return ic
    except Exception:
        pass
    for path in (':/icons/%s.svg' % name, ':/icons/parametric/%s.svg' % name, ':/icons/tools/%s.svg' % name):
        ic = QtGui.QIcon(path)
        if not ic.isNull():
            return ic
    return QtGui.QIcon()


def menu():
    """Shape Maker start window: big picture buttons, one line each."""
    from PySide import QtGui, QtCore
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Shape Maker - what do you want to make?')
    lay = QtGui.QGridLayout(d)
    for i, (cmd, text, tip, icon) in enumerate(TOOLS):
        b = QtGui.QToolButton()
        b.setIcon(_icon(icon))
        b.setIconSize(QtCore.QSize(48, 48))
        b.setText(text)
        b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        b.setMinimumSize(150, 96)
        b.setToolTip(tip)
        b.clicked.connect(lambda checked=False, n=cmd: (d.accept(), Gui.runCommand(n)))
        lb = QtGui.QLabel(tip)
        lb.setWordWrap(True)
        lb.setMaximumWidth(170)
        r, c = divmod(i, 3)
        lay.addWidget(b, r * 2, c, QtCore.Qt.AlignHCenter)
        lay.addWidget(lb, r * 2 + 1, c, QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop)
    tipl = QtGui.QLabel('Tip: a part like a ribbed block with tapered ends? Start with Ribbed Block. '
                        'Any other turned shape: draw the half profile, then Turned Profile.')
    tipl.setWordWrap(True)
    lay.addWidget(tipl, 4, 0, 1, 3)
    ex = getattr(d, 'exec', None) or d.exec_
    ex()


def guard(title, fn):
    try:
        fn()
    except UserError as e:
        LC.info(title, str(e))
    except Exception as e:
        LC.fail(title, e)
