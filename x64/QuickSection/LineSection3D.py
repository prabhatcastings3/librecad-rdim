# -*- coding: utf-8 -*-
# 3D Section by lines (Lite) - Built by A.S.P.
# Draw lines on the 3D view (LibreCAD style snaps on every edge, N / Tab = next snap).
# Right-click ends a line; the next can start anywhere. Finish checks they make one joined path. The chain becomes a
# cutting wall square to the screen. The part is split into pieces you can move and rotate (any axis, any degree).
# Undo Section brings the full part back. Keep Pieces / Pieces to New File keep them fixed.
import math
import FreeCAD as App
import Part
import LiteCommon as LC

PIECE_COLORS = [(0.95, 0.60, 0.15), (0.35, 0.60, 0.90), (0.45, 0.78, 0.45),
                (0.85, 0.40, 0.45), (0.70, 0.55, 0.85), (0.90, 0.85, 0.35)]


# ---------------------------------------------------------------- geometry (no GUI)
def wall_shape(pts, d, L):
    """Polyline pts (3D) swept along view direction d: a stepped wall that runs past the part."""
    d = App.Vector(d)
    d.normalize()
    p = [App.Vector(x) for x in pts]
    c = p[0]
    p = [q - d * ((q - c).dot(d)) for q in p]  # flat on one plane square to the view
    clean = [p[0]]
    for q in p[1:]:
        if (q - clean[-1]).Length > 1e-6:
            clean.append(q)
    if len(clean) < 2:
        raise RuntimeError('draw at least one line (2 points).')
    a = clean[0] - clean[1]
    a.normalize()
    b = clean[-1] - clean[-2]
    b.normalize()
    clean[0] = clean[0] + a * L
    clean[-1] = clean[-1] + b * L
    w = Part.makePolygon([q - d * L for q in clean])
    return w.extrude(d * (2 * L))


def tangent_points(P, C, r, N):
    """Points on circle (centre C, radius r, axis N) where a line from P just touches it."""
    import math
    N = App.Vector(N)
    N.normalize()
    Pp = P - N * ((P - C).dot(N))
    w = Pp - C
    dd = w.Length
    if dd <= r + 1e-9:
        return []
    w.normalize()
    t = N.cross(w)
    a = math.acos(r / dd)
    return [C + (w * math.cos(a) + t * math.sin(a)) * r,
            C + (w * math.cos(a) - t * math.sin(a)) * r]


def _base_of(obj):
    try:
        body = obj.getParentGeoFeatureGroup()
        if body is not None and body.TypeId == 'PartDesign::Body':
            return body
    except Exception:
        pass
    return obj


def make(obj, pts, d, name=None, up=None):
    """Split obj with the wall. Returns the section group (holds wall, split, pieces)."""
    import BOPTools.SplitFeatures as SF
    doc = obj.Document
    if name is None:
        k = 1
        while doc.getObject('LineSection%03d' % k):
            k += 1
        name = 'LineSection%03d' % k
    L = obj.Shape.BoundBox.DiagonalLength * 2 + 10
    grp = doc.addObject('App::DocumentObjectGroup', name)
    grp.Label = '3D Section ' + name[-3:]
    grp.addProperty('App::PropertyLink', 'LiteBase', 'Lite', 'part that was cut')
    grp.addProperty('App::PropertyVector', 'LiteDir', 'Lite', 'view direction')
    grp.LiteBase = obj
    grp.LiteDir = App.Vector(d)
    grp.addProperty('App::PropertyVectorList', 'LitePts', 'Lite', 'drawn points')
    grp.LitePts = [App.Vector(q) for q in pts]
    grp.addProperty('App::PropertyVector', 'LiteUp', 'Lite', 'screen up when drawn')
    grp.LiteUp = App.Vector(up) if up is not None else App.Vector()
    wall = doc.addObject('Part::Feature', name + '_Wall')
    wall.Shape = wall_shape(pts, d, L)
    sl = SF.makeSlice(name + '_Split')
    sl.Base = obj
    sl.Tools = [wall]
    sl.Mode = 'Split'
    doc.recompute()
    solids = sl.Shape.Solids if not sl.Shape.isNull() else []
    if len(solids) < 2:
        for o in (sl, wall, grp):
            doc.removeObject(o.Name)
        raise RuntimeError('the lines do not cut the part. Draw them across the part.')
    grp.addObject(wall)
    grp.addObject(sl)
    pieces = []
    for i in range(len(solids)):
        f = doc.addObject('Part::FeaturePython', '%s_Piece%d' % (name, i + 1))
        _PieceSrc(f, sl, i)
        if App.GuiUp:
            try:
                f.ViewObject.Proxy = 0
            except Exception:
                pass
        f.Label = 'Piece %d' % (i + 1)
        grp.addObject(f)
        pieces.append(f)
    doc.recompute()
    if App.GuiUp:
        for o in (wall, sl):
            o.ViewObject.Visibility = False
        obj.ViewObject.Visibility = False
        try:
            grp.ViewObject.Visibility = True
        except Exception:
            pass
        for i, f in enumerate(pieces):
            f.ViewObject.Visibility = True
            try:
                f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
            except Exception:
                pass
    LC.log('3D Section by lines: %s cut in %d pieces' % (obj.Label, len(pieces)))
    return grp


class _PieceSrc:
    """One solid of the split, linked: updates when the part changes."""
    def __init__(self, fp, split, idx):
        fp.addProperty('App::PropertyLink', 'Split', 'Lite', 'split result')
        fp.addProperty('App::PropertyInteger', 'Index', 'Lite', 'piece number')
        fp.Split = split
        fp.Index = idx
        fp.Proxy = self

    def execute(self, fp):
        s = fp.Split.Shape.Solids if fp.Split and not fp.Split.Shape.isNull() else []
        if fp.Index < len(s):
            pl = fp.Placement  # keep where the user moved the piece
            fp.Shape = s[fp.Index].copy()
            fp.Placement = pl

    def dumps(self):
        return None

    def loads(self, state):
        return None


def sections(doc):
    return [o for o in doc.Objects if o.TypeId == 'App::DocumentObjectGroup' and hasattr(o, 'LiteBase')]


def pieces(grp):
    return [o for o in grp.Group if hasattr(o, 'Index') and hasattr(o, 'Split')]


def piece_shape(f):
    return f.Shape.copy()


def spread(grp, gap=None):
    """Move the pieces apart, square to the view, so you can see inside."""
    d = App.Vector(grp.LiteDir)
    d.normalize()
    ps = pieces(grp)
    if not ps:
        return
    allc = App.Vector()
    cs = []
    for lk in ps:
        c = lk.Shape.BoundBox.Center - lk.Placement.Base
        cs.append(c)
        allc = allc + c
    allc = allc * (1.0 / len(ps))
    if gap is None:
        gap = grp.LiteBase.Shape.BoundBox.DiagonalLength * 0.3
    for lk, c in zip(ps, cs):
        v = c - allc
        v = v - d * v.dot(d)
        if v.Length < 1e-6:
            continue
        v.normalize()
        lk.Placement = App.Placement(v * gap, App.Rotation())
    grp.Document.recompute()


def axis_vector(name, view_dir=None, view_up=None, view_right=None, custom=None):
    """Turning axis: X / Y / Z, the three screen axes, or a custom (x, y, z)."""
    n = (name or 'Z').strip().lower()
    if n.startswith('custom'):
        v = App.Vector(*custom) if custom is not None else App.Vector()
    elif n in ('x', 'y', 'z'):
        v = App.Vector(*[1.0 if n == a else 0.0 for a in 'xyz'])
    elif 'flat' in n:
        v = App.Vector(view_dir or App.Vector(0, 0, 1))
    elif 'left' in n or 'vertical' in n:      # screen left-right: turn about the screen's up axis
        v = App.Vector(view_up or App.Vector(0, 1, 0))
    elif 'up' in n or 'horizontal' in n:        # screen up-down: turn about the screen's right axis
        v = App.Vector(view_right or App.Vector(1, 0, 0))
    else:
        raise RuntimeError('unknown axis %s' % name)
    if v.Length < 1e-9:
        raise RuntimeError('the custom axis is zero: give X, Y or Z a value.')
    v.normalize()
    return v


def rotate_pieces(grp, objs, axis, deg, about='piece'):
    """Turn pieces by deg (any value; minus = other way) about axis.
    about: 'piece' = each piece about its own centre, 'all' = about the centre of all pieces, or a point."""
    objs = list(objs) if objs else pieces(grp)
    if not objs:
        return []
    axis = App.Vector(axis)
    if isinstance(about, App.Vector):
        fixed = about
    elif about == 'all':
        bb = objs[0].Shape.BoundBox
        for o in objs[1:]:
            bb.add(o.Shape.BoundBox)
        fixed = bb.Center
    else:
        fixed = None
    for o in objs:
        c = fixed if fixed is not None else o.Shape.BoundBox.Center
        r = App.Placement(App.Vector(), App.Rotation(axis, float(deg)), c)
        o.Placement = r.multiply(o.Placement)
    grp.Document.recompute()
    return objs


def move_pieces(grp, objs, vec):
    """Move pieces by an exact vector (mm)."""
    objs = list(objs) if objs else pieces(grp)
    for o in objs:
        pl = App.Placement(o.Placement)
        pl.Base = pl.Base + App.Vector(vec)
        o.Placement = pl
    grp.Document.recompute()
    return objs


def main_cut_dir(grp):
    """Main direction of the drawn cut line: the direction with the most drawn length
    (a stepped line is judged by its long legs, not its short steps)."""
    d = App.Vector(grp.LiteDir)
    d.normalize()
    pts = [App.Vector(q) for q in grp.LitePts]
    groups = []   # [unit dir, total length]
    for a, b in zip(pts, pts[1:]):
        v = b - a
        v = v - d * v.dot(d)
        L = v.Length
        if L < 1e-9:
            continue
        v.normalize()
        for gr in groups:
            if abs(gr[0].dot(v)) > math.cos(math.radians(5)):
                gr[1] += L
                break
        else:
            groups.append([v, L])
    if not groups:
        raise RuntimeError('the cut line has no length.')
    return max(groups, key=lambda gr: gr[1])[0]


def cut_normal(grp, o):
    """Outward normal of the piece's main cut (square to the long legs of the drawn line),
    as the piece sits now. None if the piece has no cut face that way."""
    d = App.Vector(grp.LiteDir)
    d.normalize()
    m = main_cut_dir(grp)
    n0 = m.cross(d)
    n0.normalize()
    wall = grp.Document.getObject(grp.Name + '_Wall')
    sh = o.Shape.copy()
    sh.Placement = App.Placement()
    score = 0.0
    for f in sh.Faces:
        try:
            if f.Surface.__class__.__name__ != 'Plane':
                continue
            if wall is not None and Part.Vertex(f.CenterOfMass).distToShape(wall.Shape)[0] > 1e-3:
                continue
            u0, u1, v0, v1 = f.ParameterRange
            fn = App.Vector(f.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
            if abs(fn.dot(n0)) > 0.99:
                score += f.Area * (1 if fn.dot(n0) > 0 else -1)
        except Exception:
            pass
    if abs(score) < 1e-9:
        return None
    n = n0 if score > 0 else n0 * -1.0
    return o.Placement.Rotation.multVec(n)


def face_to_me(grp, objs, view_dir, about='piece'):
    """Turn each piece so its cut face looks straight at you (square to the screen)."""
    objs = list(objs) if objs else pieces(grp)
    to_me = App.Vector(view_dir) * -1.0
    to_me.normalize()
    cen = turn_centres(objs, about)
    done = []
    for o, c in zip(objs, cen):
        n = cut_normal(grp, o)
        if n is None:
            continue
        ax = o.Placement.Rotation.multVec(main_cut_dir(grp))   # turn about the long legs of the cut line
        nn = n - ax * n.dot(ax)
        tt = to_me - ax * to_me.dot(ax)
        if nn.Length < 1e-9 or tt.Length < 1e-9:
            rot = App.Rotation(n, to_me)
        else:
            nn.normalize()
            tt.normalize()
            ang = math.degrees(math.atan2(nn.cross(tt).dot(ax), nn.dot(tt)))
            rot = App.Rotation(ax, ang)
        r = App.Placement(App.Vector(), rot, c)
        o.Placement = r.multiply(o.Placement)
        done.append(o)
    if done:
        try:
            import SectionFace as SF
            f = SF.face_of(grp)
            if f is not None:
                SF.follow(f, done[0])
        except Exception as e:
            LC.log('face follow: %s' % e)
    grp.Document.recompute()
    if not done:
        raise RuntimeError('could not find the cut face on these pieces.')
    return done


def rotate_from(objs, bases, axis, deg, centres):
    """Preview turn: each piece = its start placement turned by deg about its centre."""
    for o, b, c in zip(objs, bases, centres):
        o.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(axis), float(deg)), c).multiply(b)


def turn_centres(objs, about='piece'):
    if isinstance(about, App.Vector):
        return [App.Vector(about)] * len(objs)
    if about == 'all' and objs:
        bb = objs[0].Shape.BoundBox
        for o in objs[1:]:
            bb.add(o.Shape.BoundBox)
        return [bb.Center] * len(objs)
    return [o.Shape.BoundBox.Center for o in objs]


def pick_axis(sub):
    """From a picked edge / circle / face / point: (axis or None, point)."""
    if sub is None:
        raise RuntimeError('nothing picked.')
    if sub.ShapeType == 'Vertex':
        return None, App.Vector(sub.Point)
    if sub.ShapeType == 'Edge':
        c = sub.Curve
        if hasattr(c, 'Axis') and hasattr(c, 'Center') and hasattr(c, 'Radius'):
            a = App.Vector(c.Axis)
            a.normalize()
            return a, App.Vector(c.Center)
        a, b = sub.Vertexes[0].Point, sub.Vertexes[-1].Point
        if (b - a).Length < 1e-9:
            raise RuntimeError('pick a straight edge, a circle or a point.')
        v = b - a
        v.normalize()
        return v, App.Vector(a)
    if sub.ShapeType == 'Face':
        try:
            u0, u1, v0, v1 = sub.ParameterRange
            n = sub.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            return App.Vector(n), sub.CenterOfMass
        except Exception:
            pass
    raise RuntimeError('pick a straight edge, a circle, a flat face or a point.')


def typed_point(text, last, right, up, toward=None):
    """Next point from typed text, LibreCAD style (mm on the screen plane):
    '40<90' = 40 long at 90 deg (0 = right, 90 = up), '@20,10' or '20,10' = 20 right and 10 up,
    '40' = 40 long toward the mouse."""
    t = (text or '').strip().replace(' ', '')
    if not t:
        raise RuntimeError('type a length like 40<90 or @20,10')
    if last is None:
        raise RuntimeError('click the first point, then type the next ones.')
    right, up = App.Vector(right), App.Vector(up)
    if '<' in t:
        a, b = t.lstrip('@').split('<', 1)
        L, ang = float(a), math.radians(float(b))
        return last + right * (L * math.cos(ang)) + up * (L * math.sin(ang))
    if ',' in t:
        a, b = t.lstrip('@').split(',', 1)
        return last + right * float(a) + up * float(b)
    L = float(t.lstrip('@'))
    if toward is None or (App.Vector(toward) - last).Length < 1e-9:
        return last + right * L
    v = App.Vector(toward) - last
    v.normalize()
    return last + v * L


def reset_pieces(grp, objs=None):
    """Put pieces back where they were cut (no move, no turn)."""
    objs = list(objs) if objs else pieces(grp)
    for o in objs:
        o.Placement = App.Placement()
    grp.Document.recompute()
    return objs


def undo(grp):
    """Remove the section: pieces, wall and split go, the full part shows again."""
    doc = grp.Document
    base = grp.LiteBase
    names = [o.Name for o in grp.Group]
    for o in doc.Objects:  # flat face for the drawing: removed only when no drawing uses it
        if getattr(o, 'Section', None) is grp and getattr(o, 'Flat', False):
            if not [x for x in o.InList if x.isDerivedFrom('TechDraw::DrawView')]:
                names.append(o.Name)
    names.reverse()
    for n in names:
        if doc.getObject(n):
            doc.removeObject(n)
    doc.removeObject(grp.Name)
    if base is not None and App.GuiUp:
        base.ViewObject.Visibility = True
    doc.recompute()


def keep(grp):
    """Fixed copies of the pieces (where you moved them). Linked section removed. Part stays, hidden."""
    doc = grp.Document
    out = doc.addObject('App::DocumentObjectGroup', 'KeptPieces')
    out.Label = 'Kept pieces (%s)' % grp.LiteBase.Label
    made = []
    for i, lk in enumerate(pieces(grp)):
        f = doc.addObject('Part::Feature', 'KeptPiece')
        f.Shape = piece_shape(lk)
        f.Label = 'Kept piece %d' % (i + 1)
        out.addObject(f)
        made.append(f)
    base = grp.LiteBase
    undo(grp)
    if App.GuiUp:
        base.ViewObject.Visibility = False
        for i, f in enumerate(made):
            f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
    doc.recompute()
    return out


def to_new_file(grp, path=None):
    """Pieces (where you moved them) as fixed parts in a new file. This file is not changed."""
    src = grp.Document
    nd = App.newDocument('Pieces')
    for i, lk in enumerate(pieces(grp)):
        f = nd.addObject('Part::Feature', 'Piece%d' % (i + 1))
        f.Shape = piece_shape(lk)
        f.Label = 'Piece %d' % (i + 1)
    nd.recompute()
    if App.GuiUp:
        for i, f in enumerate(nd.Objects):
            try:
                f.ViewObject.ShapeColor = PIECE_COLORS[i % len(PIECE_COLORS)]
            except Exception:
                pass
    if path:
        nd.saveAs(path)
    try:
        App.setActiveDocument(src.Name) if not App.GuiUp else None
    except Exception:
        pass
    return nd


# ---------------------------------------------------------------- lines drawn in several goes (no GUI)
class ChainError(Exception):
    """A drawn path that cannot cut. pt = where to look (shown with a red mark)."""
    def __init__(self, msg, pt=None):
        Exception.__init__(self, msg)
        self.pt = pt


def _basis(d):
    d = App.Vector(d)
    d.normalize()
    a = App.Vector(1, 0, 0) if abs(d.x) < 0.9 else App.Vector(0, 1, 0)
    u = d.cross(a)
    u.normalize()
    v = d.cross(u)
    v.normalize()
    return d, u, v


def _seg2(p, a, b):
    """Distance from 2D point p to segment a-b, and t (0..1) along it."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    qx, qy = ax + dx * t, ay + dy * t
    return ((p[0] - qx) ** 2 + (p[1] - qy) ** 2) ** 0.5, t


def _seg_seg(a, b, c, d):
    """2D: smallest distance between segments a-b and c-d, and the point on a-b where it happens."""
    best = None
    for p, s0, s1, own in ((c, a, b, False), (d, a, b, False), (a, c, d, True), (b, c, d, True)):
        dd, t = _seg2(p, s0, s1)
        q = (s0[0] + (s1[0] - s0[0]) * t, s0[1] + (s1[1] - s0[1]) * t) if not own else p
        if best is None or dd < best[0]:
            best = (dd, q)
    # proper crossing
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != d2:
        t = d1 / (d1 - d2)
        return 0.0, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    return best


def check_chains(chains, d, joined=True, tol=1e-3):
    """Lines drawn in several goes (right-click ends one, the next can start anywhere).
    Together they must make ONE open path: each line joins another only at a free end,
    no branches, no crossings, no going back over a line, no closed loop.
    joined=True also needs every line connected. Returns the path as one list of points.
    Raises ChainError(message, point) telling what to correct."""
    d, u, v = _basis(d)
    nodes = []

    def node(q):
        for i, n in enumerate(nodes):
            w = q - n
            w = w - d * w.dot(d)
            if w.Length <= tol:
                return i
        nodes.append(App.Vector(q))
        return len(nodes) - 1

    segs = []
    for ch in chains:
        idx = []
        for q in ch:
            k = node(App.Vector(q))
            if not idx or idx[-1] != k:
                idx.append(k)
        for a, b in zip(idx, idx[1:]):
            segs.append((a, b))
    if not segs:
        raise ChainError('Draw at least one line (2 points).')
    p2 = [(n.dot(u), n.dot(v)) for n in nodes]
    mm = lambda a, b: ((p2[a][0] - p2[b][0]) ** 2 + (p2[a][1] - p2[b][1]) ** 2) ** 0.5
    seen = set()
    for a, b in segs:
        k = (min(a, b), max(a, b))
        if k in seen:
            raise ChainError('A line is drawn twice (it goes back over another line). Remove one of them with Back.',
                             (nodes[a] + nodes[b]) * 0.5)
        seen.add(k)
    for i in range(len(segs)):
        a, b = segs[i]
        for j in range(i + 1, len(segs)):
            c, e = segs[j]
            shared = {a, b} & {c, e}
            if shared:
                n = shared.pop()
                o1 = b if a == n else a
                o2 = e if c == n else c
                if len({a, b, c, e}) == 2:
                    continue
                w1 = (p2[o1][0] - p2[n][0], p2[o1][1] - p2[n][1])
                w2 = (p2[o2][0] - p2[n][0], p2[o2][1] - p2[n][1])
                l1, l2 = mm(o1, n), mm(o2, n)
                if l1 > tol and l2 > tol:
                    cosang = (w1[0] * w2[0] + w1[1] * w2[1]) / (l1 * l2)
                    if cosang > 0.9998:
                        raise ChainError('The line turns back over the line before it. A cut must not go back '
                                         'on itself. Use Back and draw it again.', nodes[n])
                continue
            dd, q = _seg_seg(p2[a], p2[b], p2[c], p2[e])
            if dd <= tol:
                pt = u * q[0] + v * q[1] + d * nodes[a].dot(d)
                ends = [x for x in (a, b, c, e) if ((p2[x][0] - q[0]) ** 2 + (p2[x][1] - q[1]) ** 2) ** 0.5 <= tol * 10]
                if ends:
                    raise ChainError('A line end touches the MIDDLE of another line. Lines may join only end to end '
                                     '(use End snap on the free end).', pt)
                raise ChainError('Two lines cross here. A cut path must not cross itself.', pt)
    deg = {}
    adj = {}
    for a, b in segs:
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    for n, k in deg.items():
        if k > 2:
            raise ChainError('%d lines meet at this point. A cut path can not branch: only 2 lines may meet at a corner.' % k,
                             nodes[n])
    comps = []
    left = set(deg)
    while left:
        s = left.pop()
        st, comp = [s], {s}
        while st:
            x = st.pop()
            for y in adj[x]:
                if y not in comp:
                    comp.add(y)
                    left.discard(y)
                    st.append(y)
        comps.append(comp)
    for comp in comps:
        if all(deg[n] == 2 for n in comp):
            raise ChainError('The lines make a closed loop. A cut path needs two open ends: remove the last line with Back.',
                             nodes[min(comp)])
    if not joined:
        return None
    if len(comps) > 1:
        best = None
        for i in range(len(comps)):
            for j in range(len(comps)):
                if i == j:
                    continue
                for a in comps[i]:
                    if deg[a] != 1:
                        continue
                    for b in comps[j]:
                        if deg[b] == 1 and (best is None or mm(a, b) < best[0]):
                            best = (mm(a, b), a, b)
        gap, a, b = best
        raise ChainError('The lines are not joined: gap of %.2f mm here (%d separate pieces of line). '
                         'Start or end each line on a free end of another line (End snap), '
                         'or use Back to remove the wrong one.' % (gap, len(comps)), nodes[a])
    start = [n for n in deg if deg[n] == 1][0]
    path, prev, cur = [start], None, start
    while True:
        nxt = [y for y in adj[cur] if y != prev]
        if not nxt:
            break
        prev, cur = cur, nxt[0]
        path.append(cur)
    return [App.Vector(nodes[n]) for n in path]


# ---------------------------------------------------------------- snaps on the whole model (no GUI)
class SnapData:
    """Snap points of EVERY edge of the model (also edges behind faces), not only the one under the mouse.
    project(proj) maps them to the screen once per camera; candidates() lists all snaps near the mouse,
    nearest first, so N / Tab can step to the one you want."""
    MAXE = 30000

    def __init__(self, shapes):
        self.edges = []
        for s in shapes:
            try:
                self.edges += list(s.Edges)
            except Exception:
                pass
        self.edges = self.edges[:self.MAXE]
        size = 1.0
        for s in shapes:
            try:
                size = max(size, s.BoundBox.DiagonalLength)
            except Exception:
                pass
        defl = size / 400.0
        self.ends, self.mids, self.cen, self.polys = [], [], {}, []
        self._ix = {}
        seen = set()
        for i, e in enumerate(self.edges):
            for vx in e.Vertexes:
                k = (round(vx.Point.x, 5), round(vx.Point.y, 5), round(vx.Point.z, 5))
                if k not in seen:
                    seen.add(k)
                    self.ends.append((App.Vector(vx.Point), i))
            try:
                self.mids.append((e.valueAt((e.FirstParameter + e.LastParameter) / 2.0), i))
            except Exception:
                pass
            try:
                c = e.Curve
                if hasattr(c, 'Center') and hasattr(c, 'Radius'):
                    self.cen[i] = (App.Vector(c.Center), c.Radius, App.Vector(c.Axis))
            except Exception:
                pass
            try:
                pl = list(e.discretize(Deflection=defl))
            except Exception:
                pl = [App.Vector(v.Point) for v in e.Vertexes]
            if len(pl) > 64:
                pl = pl[::len(pl) // 64 + 1] + [pl[-1]]
            self.polys.append(pl)
        cl, seen = [], set()
        for i, (c, r, a) in self.cen.items():
            k = (round(c.x, 5), round(c.y, 5), round(c.z, 5))
            if k not in seen:
                seen.add(k)
                cl.append((c, i))
        self.cens = cl
        self.s_ends = self.s_mids = self.s_cens = None
        self.s_polys = []

    def project(self, proj):
        P = lambda lst: [(proj(p), p, i) for p, i in lst]
        self.s_ends, self.s_mids, self.s_cens = P(self.ends), P(self.mids), P(self.cens)
        self.s_polys = []
        for pl in self.polys:
            sp = [proj(q) for q in pl]
            if len(sp) < 2 or any(s is None for s in sp):
                self.s_polys.append(None)
                continue
            xs = [s[0] for s in sp]
            ys = [s[1] for s in sp]
            self.s_polys.append((sp, min(xs), max(xs), min(ys), max(ys)))

    def _inter(self, i):
        if i not in self._ix:
            e = self.edges[i]
            bb = e.BoundBox
            bb.enlarge(1e-3)
            out = []
            for j, o in enumerate(self.edges):
                if j != i and o.BoundBox.intersect(bb):
                    try:
                        out += [App.Vector(v.Point) for v in e.section(o).Vertexes]
                    except Exception:
                        pass
            self._ix[i] = out
        return self._ix[i]

    def candidates(self, cur, on, pix, proj, extra=(), ref=None):
        """All snaps near screen point cur: list of (kind, point, edge index or -1), best first."""
        x, y = cur
        out = []

        def add(lst, kind):
            for s, p, i in lst:
                if s is not None:
                    dd = ((s[0] - x) ** 2 + (s[1] - y) ** 2) ** 0.5
                    if dd <= pix:
                        out.append((0, dd, kind, p, i))
        if on.get('End'):
            add(self.s_ends or [], 'End')
            add([(proj(p), p, -1) for p in extra], 'End')
        if on.get('Mid'):
            add(self.s_mids or [], 'Mid')
        if on.get('Center'):
            add(self.s_cens or [], 'Center')
        near = []
        r = pix * 3
        for i, sp in enumerate(self.s_polys):
            if sp is None:
                continue
            pts, x0, x1, y0, y1 = sp
            if x < x0 - r or x > x1 + r or y < y0 - r or y > y1 + r:
                continue
            best = None
            for k in range(len(pts) - 1):
                dd, t = _seg2((x, y), pts[k], pts[k + 1])
                if best is None or dd < best[0]:
                    best = (dd, k, t)
            if best[0] <= r:
                near.append((best[0], i, best[1], best[2]))
        near.sort()
        near = near[:8]
        for dd, i, k, t in near:
            e = self.edges[i]
            if on.get('Center') and dd <= pix and i in self.cen:
                out.append((0, dd + 0.5, 'Center', self.cen[i][0], i))
            if on.get('Tangent') and ref is not None and i in self.cen:
                C, R, A = self.cen[i]
                for q in tangent_points(ref, C, R, A):
                    try:
                        if e.distToShape(Part.Vertex(q))[0] > 1e-4:
                            continue
                    except Exception:
                        pass
                    s = proj(q)
                    if s is not None:
                        d2 = ((s[0] - x) ** 2 + (s[1] - y) ** 2) ** 0.5
                        if d2 <= r:
                            out.append((0 if d2 <= pix else 2, d2, 'Tangent', q, i))
            if dd > pix:
                continue
            if on.get('Intersection'):
                for q in self._inter(i):
                    s = proj(q)
                    if s is not None:
                        d2 = ((s[0] - x) ** 2 + (s[1] - y) ** 2) ** 0.5
                        if d2 <= pix:
                            out.append((0, d2, 'Intersection', q, i))
            if on.get('On Edge'):
                pl = self.polys[i]
                q = pl[k] + (pl[k + 1] - pl[k]) * t
                try:
                    q = App.Vector(e.distToShape(Part.Vertex(q))[1][0][0])
                except Exception:
                    pass
                out.append((1, dd, 'On Edge', q, i))
        out.sort(key=lambda c: (c[0], c[1]))
        res = []
        for rk, dd, kind, p, i in out:
            if any((p - q).Length < 1e-6 for _k, q, _i in res):
                continue
            res.append((kind, p, i))
        return res


# ---------------------------------------------------------------- GUI: snap bar + drawing
SNAPS = [('Free', 'No snap: point where you click', False),
         ('End', 'Endpoint / corner', True),
         ('Mid', 'Middle of an edge', True),
         ('Center', 'Centre of a circle or arc', True),
         ('Intersection', 'Where two edges cross', True),
         ('On Edge', 'Nearest point on an edge', True),
         ('Tangent', 'Line from the last point just touching a circle or arc', True),
         ('Grid', 'Grid points (size next to it)', False),
         ('Ortho', 'Straight across / up lines. Other snaps still work: the line stops level with the snapped point', False)]

_bar = {}
_active = [None]


def _mw():
    import FreeCADGui as Gui
    return Gui.getMainWindow()


def _current_section():
    import FreeCADGui as Gui
    doc = App.ActiveDocument
    if doc is None:
        return None
    for s in Gui.Selection.getSelection():
        for g in sections(doc):
            if s in g.Group or s == g:
                return g
    secs = sections(doc)
    return secs[-1] if secs else None


def _sec_action(fn):
    def run():
        try:
            g = _current_section()
            if g is None:
                LC.info('3D Section', 'No 3D Section in this file yet.')
                return
            fn(g)
        except Exception as e:
            LC.fail('3D Section', e)
    return run


def _do_move(g):
    import FreeCADGui as Gui
    sel = [s for s in Gui.Selection.getSelection() if s in pieces(g)]
    if not sel:
        LC.info('Move Piece', 'Click one piece in the 3D view (or tree) first, then press Move Piece.\n'
                'Drag the arrows to move it, the rings to turn it. Click OK in the panel when done.')
        return
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sel[0])
    Gui.runCommand('Std_TransformManip')


def _do_edit(g):
    if not hasattr(g, 'LitePts') or len(g.LitePts) < 2:
        LC.info('Edit Lines', 'This cut has no saved lines (made with an older version).')
        return
    if _active[0] is not None:
        _active[0].cancel()
    Drawer(g.LiteBase, pts=list(g.LitePts), d=App.Vector(g.LiteDir), replace=g)


def _do_spread(g):
    g.Document.openTransaction('Spread pieces')
    spread(g)
    g.Document.commitTransaction()


def _do_undo(g):
    g.Document.openTransaction('Undo Section')
    undo(g)
    g.Document.commitTransaction()


def _do_keep(g):
    g.Document.openTransaction('Keep Pieces')
    keep(g)
    g.Document.commitTransaction()
    LC.info('Keep Pieces', 'Pieces kept as fixed parts in the tree (group "Kept pieces").\nYour original part is hidden, not changed.')


def _do_newfile(g):
    from PySide import QtGui
    import os
    start = g.Document.FileName or os.path.join(os.path.expanduser('~'), 'Pieces.FCStd')
    start = os.path.join(os.path.dirname(start), (g.Document.Label or 'Part') + '_pieces.FCStd')
    path, _f = QtGui.QFileDialog.getSaveFileName(_mw(), 'Save pieces to new file', start, 'FreeCAD file (*.FCStd)')
    if not path:
        return
    if not path.lower().endswith('.fcstd'):
        path += '.FCStd'
    to_new_file(g, path)
    LC.info('Pieces to New File', 'Saved:\n%s\n\nIt is open in a new tab.' % path)


ROT_AXES = ('Screen vertical (turn left-right)', 'Screen horizontal (tip toward you)', 'Screen flat (spin)', 'X', 'Y', 'Z', 'Custom')


def _view_axes():
    import FreeCADGui as Gui
    try:
        v = Gui.ActiveDocument.ActiveView
        o = v.getCameraOrientation()
        d = v.getViewDirection()
        return App.Vector(d), o.multVec(App.Vector(0, 1, 0)), o.multVec(App.Vector(1, 0, 0))
    except Exception:
        return App.Vector(0, 0, -1), App.Vector(0, 1, 0), App.Vector(1, 0, 0)


def _who_targets(g, who):
    import FreeCADGui as Gui
    grp = _current_section() or g
    if grp is None or grp.Document is None:
        raise RuntimeError('the 3D Section is gone.')
    ps = pieces(grp)
    if who.currentIndex() == 1:
        return grp, ps
    sel = [o for o in Gui.Selection.getSelection() if o in ps]
    if not sel:
        return grp, ps   # nothing clicked: turn all pieces
    return grp, sel


def _picked():
    """First picked sub-element (edge, circle, face or point) in the 3D view."""
    import FreeCADGui as Gui
    for sx in Gui.Selection.getSelectionEx('', 0):
        for sub, nm in zip(sx.SubObjects, sx.SubElementNames):
            if sub is not None and not sub.isNull():
                return sub
    raise RuntimeError('click an edge, a circle, a flat face or a corner point of the model first, then Pick.')


def _row(*ws):
    from PySide import QtGui
    w = QtGui.QWidget()
    h = QtGui.QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    for x in ws:
        h.addWidget(x)
    return w


def _do_rotate(g):
    """Rotate Pieces: any axis (screen, X, Y, Z, own, picked edge), any degree, live preview."""
    from PySide import QtGui, QtCore
    old = _bar.get('rot')
    if old is not None:
        try:
            old.show()
            old.raise_()
            return
        except Exception:
            pass
    dlg = QtGui.QDialog(_mw())
    dlg.setWindowTitle('Rotate Pieces - Lite')
    lay = QtGui.QFormLayout(dlg)
    who = QtGui.QComboBox()
    who.addItems(['Selected pieces', 'All pieces'])
    lay.addRow('Turn:', who)
    ax = QtGui.QComboBox()
    ax.addItems(list(ROT_AXES) + ['Picked edge'])
    lay.addRow('Axis:', ax)
    cus = []
    for t, val in (('X', 0.0), ('Y', 0.0), ('Z', 1.0)):
        b = QtGui.QDoubleSpinBox()
        b.setRange(-1e6, 1e6)
        b.setDecimals(3)
        b.setValue(val)
        b.setPrefix(t + ' ')
        cus.append(b)
    cw = _row(*cus)
    cw.setEnabled(False)
    lay.addRow('Custom axis:', cw)
    ab = QtGui.QComboBox()
    ab.addItems(['Each piece about its own centre', 'All together about their common centre', 'About the picked point'])
    lay.addRow('Turn about:', ab)
    pick = QtGui.QPushButton('Pick from selection')
    pick.setToolTip('Click an edge (axis), a circle (its centre line), a flat face (square to it) or a point '
                    '(turn about it) in the 3D view, then press this')
    plab = QtGui.QLabel('nothing picked')
    lay.addRow(_row(pick, plab))
    ang = QtGui.QDoubleSpinBox()
    ang.setRange(-36000, 36000)
    ang.setDecimals(3)
    ang.setSuffix(' deg')
    ang.setToolTip('Any degree. Minus turns the other way.')
    sld = QtGui.QSlider(QtCore.Qt.Horizontal)
    sld.setRange(-180, 180)
    sld.setToolTip('Drag to turn and watch (live)')
    lay.addRow('Angle:', _row(ang, sld))
    qb = []
    for v in (5, 15, 30, 45, 90, 180):
        b = QtGui.QPushButton(str(v))
        b.setMaximumWidth(40)
        b.clicked.connect(lambda checked=False, v=v: ang.setValue(v))
        qb.append(b)
    lay.addRow('Quick:', _row(*qb))
    live = QtGui.QCheckBox('Live preview (pieces turn while you change the angle; Apply keeps it)')
    live.setChecked(True)
    lay.addRow(live)
    fm = QtGui.QPushButton('Cut face to me')
    fm.setToolTip('One click: turn the piece(s) so the cut face looks straight at you in this view')
    lay.addRow(fm)
    bt = {}
    for t in ('Apply', 'Turn back', 'Reset', 'Close'):
        bt[t] = QtGui.QPushButton(t)
    lay.addRow(_row(*bt.values()))
    bt['Apply'].setToolTip('Keep the turn (Ctrl+Z undoes it)')
    bt['Turn back'].setToolTip('Same angle the other way')
    bt['Reset'].setToolTip('Put the pieces back where they were cut (no move, no turn)')
    st = dict(objs=None, bases=None, cen=None, grp=None, axis=None, point=None, busy=False)

    def cur_axis():
        if ax.currentText() == 'Picked edge':
            if st['axis'] is None:
                raise RuntimeError('pick an edge first (click it in the 3D view, then Pick from selection).')
            return st['axis']
        d, up, right = _view_axes()
        return axis_vector(ax.currentText(), d, up, right, [b.value() for b in cus])

    def about():
        i = ab.currentIndex()
        if i == 2:
            if st['point'] is None:
                raise RuntimeError('pick a point (or edge) first, then Pick from selection.')
            return st['point']
        return 'piece' if i == 0 else 'all'

    def restore():
        if st['objs']:
            for o, b in zip(st['objs'], st['bases']):
                try:
                    o.Placement = b
                except Exception:
                    pass
            try:
                st['grp'].Document.recompute()
            except Exception:
                pass
        st.update(objs=None, bases=None, cen=None, grp=None)

    def capture():
        grp, objs = _who_targets(g, who)
        st.update(grp=grp, objs=objs, bases=[App.Placement(o.Placement) for o in objs],
                  cen=turn_centres(objs, about()))

    def preview():
        if st['busy'] or not live.isChecked():
            return
        try:
            if st['objs'] is None:
                capture()
            rotate_from(st['objs'], st['bases'], cur_axis(), ang.value(), st['cen'])
            st['grp'].Document.recompute()
        except Exception as e:
            restore()
            LC.info('Rotate Pieces', str(e))

    def set_angle(v):
        st['busy'] = True
        ang.setValue(v)
        sld.setValue(int(max(-180, min(180, round(v)))))
        st['busy'] = False

    def on_ang(v):
        if not st['busy']:
            st['busy'] = True
            sld.setValue(int(max(-180, min(180, round(v)))))
            st['busy'] = False
        preview()

    def on_sld(v):
        if not st['busy']:
            st['busy'] = True
            ang.setValue(float(v))
            st['busy'] = False
            preview()

    def changed(*a):
        cw.setEnabled(ax.currentText() == 'Custom')
        if st['objs'] is not None:
            restore()
            preview()

    def apply(sign=1):
        try:
            deg = sign * ang.value()
            restore()
            if abs(deg) < 1e-12:
                return
            grp, objs = _who_targets(g, who)
            grp.Document.openTransaction('Rotate pieces')
            rotate_pieces(grp, objs, cur_axis(), deg, about())
            grp.Document.commitTransaction()
            if live.isChecked():
                set_angle(0.0)
        except Exception as e:
            LC.info('Rotate Pieces', str(e))

    def do_pick():
        try:
            a, p = pick_axis(_picked())
            st['point'] = p
            if a is not None:
                st['axis'] = a
                ax.setCurrentIndex(ax.count() - 1)
                plab.setText('axis (%.2f, %.2f, %.2f) through (%.1f, %.1f, %.1f)' % (a.x, a.y, a.z, p.x, p.y, p.z))
            else:
                plab.setText('point (%.1f, %.1f, %.1f)' % (p.x, p.y, p.z))
            ab.setCurrentIndex(2)
        except Exception as e:
            LC.info('Rotate Pieces', str(e))

    def face_me():
        try:
            restore()
            grp, objs = _who_targets(g, who)
            grp.Document.openTransaction('Cut face to me')
            face_to_me(grp, objs, _view_axes()[0], about() if ab.currentIndex() != 2 else 'piece')
            grp.Document.commitTransaction()
            set_angle(0.0)
        except Exception as e:
            LC.info('Rotate Pieces', str(e))

    def reset():
        try:
            restore()
            grp, objs = _who_targets(g, who)
            grp.Document.openTransaction('Reset pieces')
            reset_pieces(grp, objs)
            grp.Document.commitTransaction()
            set_angle(0.0)
        except Exception as e:
            LC.info('Rotate Pieces', str(e))

    def close_ev(ev):
        restore()
        _bar['rot'] = None
        ev.accept()
    ang.valueChanged.connect(on_ang)
    sld.valueChanged.connect(on_sld)
    for w in (ax, ab, who):
        w.currentIndexChanged.connect(changed)
    live.toggled.connect(lambda on: (not on) and restore())
    pick.clicked.connect(do_pick)
    fm.clicked.connect(face_me)
    bt['Apply'].clicked.connect(lambda: apply(1))
    bt['Turn back'].clicked.connect(lambda: (set_angle(-ang.value()), preview()) if live.isChecked() else apply(-1))
    bt['Reset'].clicked.connect(reset)
    bt['Close'].clicked.connect(dlg.close)
    dlg.closeEvent = close_ev
    set_angle(0.0)
    _bar['rot'] = dlg
    dlg.show()


MOVE_DIRS = ('X', 'Y', 'Z', 'Screen right', 'Screen up', 'Toward you', 'Picked edge')


def move_vector(name, dist, view_dir=None, view_up=None, view_right=None, picked=None):
    n = name.lower()
    if n in ('x', 'y', 'z'):
        v = App.Vector(*[1.0 if n == a else 0.0 for a in 'xyz'])
    elif 'right' in n:
        v = App.Vector(view_right or App.Vector(1, 0, 0))
    elif 'up' in n:
        v = App.Vector(view_up or App.Vector(0, 1, 0))
    elif 'toward' in n:
        v = App.Vector(view_dir or App.Vector(0, 0, -1)) * -1
    elif 'picked' in n:
        if picked is None:
            raise RuntimeError('pick an edge first (click it, then Pick from selection).')
        v = App.Vector(picked)
    else:
        raise RuntimeError('unknown direction %s' % name)
    v.normalize()
    return v * float(dist)


def _do_face_me(g):
    import FreeCADGui as Gui
    grp = _current_section() or g
    ps = pieces(grp)
    sel = [o for o in Gui.Selection.getSelection() if o in ps] or ps
    grp.Document.openTransaction('Cut face to me')
    done = face_to_me(grp, sel, _view_axes()[0])
    grp.Document.commitTransaction()
    if len(done) > 1:
        spread_side(grp, done, _view_axes()[2])
    try:
        Gui.ActiveDocument.ActiveView.fitAll()
    except Exception:
        pass


def spread_side(grp, objs, right):
    """Put turned pieces side by side across the screen so both cut faces show."""
    right = App.Vector(right)
    right.normalize()
    w = max(o.Shape.BoundBox.DiagonalLength for o in objs) * 1.2
    mid = (len(objs) - 1) / 2.0
    allc = App.Vector()
    for x in objs:
        allc = allc + x.Shape.BoundBox.Center
    allc = allc * (1.0 / len(objs))
    for i, o in enumerate(objs):
        c = o.Shape.BoundBox.Center
        tgt = allc + right * (w * (i - mid))
        move = tgt - c
        move = right * move.dot(right)
        pl = App.Placement(o.Placement)
        pl.Base = pl.Base + move
        o.Placement = pl
    grp.Document.recompute()


def _do_move_exact(g):
    """Move pieces an exact distance along X, Y, Z, the screen or a picked edge."""
    from PySide import QtGui
    old = _bar.get('mov')
    if old is not None:
        try:
            old.show()
            old.raise_()
            return
        except Exception:
            pass
    dlg = QtGui.QDialog(_mw())
    dlg.setWindowTitle('Move Exact - Lite')
    lay = QtGui.QFormLayout(dlg)
    who = QtGui.QComboBox()
    who.addItems(['Selected pieces', 'All pieces'])
    lay.addRow('Move:', who)
    dr = QtGui.QComboBox()
    dr.addItems(list(MOVE_DIRS))
    lay.addRow('Direction:', dr)
    pick = QtGui.QPushButton('Pick edge from selection')
    plab = QtGui.QLabel('')
    lay.addRow(_row(pick, plab))
    dist = QtGui.QDoubleSpinBox()
    dist.setRange(-1e6, 1e6)
    dist.setDecimals(3)
    dist.setValue(10.0)
    dist.setSuffix(' mm')
    lay.addRow('Distance:', dist)
    bt = {}
    for t in ('Move', 'Move back', 'Close'):
        bt[t] = QtGui.QPushButton(t)
    lay.addRow(_row(*bt.values()))
    st = {'v': None}

    def go(sign):
        try:
            grp, objs = _who_targets(g, who)
            d, up, right = _view_axes()
            v = move_vector(dr.currentText(), sign * dist.value(), d, up, right, st['v'])
            grp.Document.openTransaction('Move pieces')
            move_pieces(grp, objs, v)
            grp.Document.commitTransaction()
        except Exception as e:
            LC.info('Move Exact', str(e))

    def do_pick():
        try:
            a, p = pick_axis(_picked())
            if a is None:
                raise RuntimeError('pick an edge (a point has no direction).')
            st['v'] = a
            dr.setCurrentIndex(len(MOVE_DIRS) - 1)
            plab.setText('(%.2f, %.2f, %.2f)' % (a.x, a.y, a.z))
        except Exception as e:
            LC.info('Move Exact', str(e))
    pick.clicked.connect(do_pick)
    bt['Move'].clicked.connect(lambda: go(1))
    bt['Move back'].clicked.connect(lambda: go(-1))
    bt['Close'].clicked.connect(dlg.close)
    _bar['mov'] = dlg
    dlg.show()


def _do_face(g):
    import SectionFace as SF
    g.Document.openTransaction('Section face')
    f, vis = SF.toggle(g)
    g.Document.commitTransaction()
    LC.log('section face %s' % ('on' if vis else 'off'))
    try:
        _mw().statusBar().showMessage('Section face %s (press Section Face again to %s it)'
                                      % ('shown' if vis else 'hidden', 'hide' if vis else 'show'), 5000)
    except Exception:
        pass


def _do_hatch(g):
    from PySide import QtGui
    import SectionFace as SF
    f = SF.face_of(g) or SF.face_of(g, True)
    dlg = QtGui.QDialog(_mw())
    dlg.setWindowTitle('Hatch - Lite')
    lay = QtGui.QFormLayout(dlg)
    mat = QtGui.QComboBox()
    mat.addItems(SF.MATERIALS)
    if f is not None:
        mat.setCurrentIndex(SF.MATERIALS.index(f.Material) if f.Material in SF.MATERIALS else 0)
    lay.addRow('Material:', mat)
    sp = QtGui.QDoubleSpinBox()
    sp.setRange(0, 100)
    sp.setDecimals(2)
    sp.setSuffix(' mm')
    sp.setSpecialValueText('Automatic (from part size)')
    sp.setValue(f.Spacing if f is not None else 0.0)
    lay.addRow('Spacing:', sp)
    an = QtGui.QDoubleSpinBox()
    an.setRange(-360, 360)
    an.setSuffix(' deg')
    an.setValue(float(f.HatchAngle) if f is not None else 45.0)
    q = QtGui.QPushButton('Opposite (135)')
    q.clicked.connect(lambda: an.setValue(135.0 if abs(an.value() - 135.0) > 1e-6 else 45.0))
    lay.addRow('Angle:', _row(an, q))
    if f is not None and f.Spacing <= 0:
        lay.addRow(QtGui.QLabel('Automatic spacing now: %.1f mm' % f.UsedSpacing))
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addRow(bb)
    if not dlg.exec_():
        return
    g.Document.openTransaction('Hatch')
    if SF.face_of(g) is None and SF.face_of(g, True) is None:
        SF.make_face(g, mat.currentText(), sp.value(), an.value())
        SF.toggle(g, True)
    else:
        SF.set_hatch(g, mat.currentText(), sp.value(), an.value())
    g.Document.commitTransaction()


def _do_drawing(g):
    import SectionFace as SF
    g.Document.openTransaction('Face to Drawing')
    v, lab, page = SF.to_drawing(g)
    g.Document.commitTransaction()
    try:
        page.ViewObject.show()
    except Exception:
        pass
    LC.info('Face to Drawing', 'SECTION %s-%s is on the page "%s" (scale %s), with its hatch.\n'
            'Drag it where you like. Export Page = PDF / DXF / SVG, or Print.' % (v.LiteLetter, v.LiteLetter, page.Label, v.Scale))


def _do_export(g):
    from PySide import QtGui
    import os
    import FreeCADGui as Gui
    import SectionFace as SF
    doc = g.Document if g is not None else App.ActiveDocument
    pages = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawPage']
    if not pages:
        LC.info('Export Page', 'No drawing page yet. Press Face to Drawing first.')
        return
    page = SF.get_page(doc)
    box = QtGui.QMessageBox(_mw())
    box.setWindowTitle('Export Page - Lite')
    box.setText('Page "%s": save as PDF, DXF or SVG, or print it.' % page.Label)
    bs = {}
    for t in ('PDF', 'DXF', 'SVG', 'Print'):
        bs[box.addButton(t, QtGui.QMessageBox.AcceptRole)] = t
    box.addButton(QtGui.QMessageBox.Cancel)
    box.exec_()
    kind = bs.get(box.clickedButton())
    if not kind:
        return
    if kind == 'Print':
        try:
            page.ViewObject.show()
            Gui.updateGui()
        except Exception:
            pass
        Gui.runCommand('Std_Print')
        return
    ext = '.' + kind.lower()
    start = os.path.join(os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser('~'),
                         (doc.Label or 'Drawing') + '_' + page.Label + ext)
    path, _f = QtGui.QFileDialog.getSaveFileName(_mw(), 'Export page as ' + kind, start, '%s (*%s)' % (kind, ext))
    if not path:
        return
    if not path.lower().endswith(ext):
        path += ext
    SF.export_page(page, path)
    LC.info('Export Page', 'Saved:\n%s' % path)


def snap_bar():
    """The Section bar: snaps, drawing buttons and piece buttons. Built once."""
    from PySide import QtGui, QtCore
    if _bar.get('tb') is not None:
        return _bar['tb']
    mw = _mw()
    tb = QtGui.QToolBar('Lite 3D Section', mw)
    tb.setObjectName('LiteSectionBar')
    tb.setProperty('liteTextOnly', True)
    tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
    mw.addToolBarBreak(QtCore.Qt.TopToolBarArea)
    mw.addToolBar(QtCore.Qt.TopToolBarArea, tb)
    try:
        mw.insertToolBarBreak(tb)
    except Exception:
        pass
    tb.addWidget(QtGui.QLabel(' Snap: '))
    acts = {}
    for name, tip, on in SNAPS:
        a = tb.addAction(name)
        a.setCheckable(True)
        a.setChecked(on)
        a.setToolTip(tip)
        acts[name] = a

    def free_toggled(chk):
        if chk:
            for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent', 'Grid'):
                acts[n].setChecked(False)
    acts['Free'].toggled.connect(free_toggled)
    for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent', 'Grid'):
        acts[n].toggled.connect(lambda chk: chk and acts['Free'].setChecked(False))
    grid = QtGui.QDoubleSpinBox()
    grid.setRange(0.1, 1000)
    grid.setValue(5.0)
    grid.setSuffix(' mm')
    grid.setToolTip('Grid size')
    tb.addWidget(grid)
    tb.addSeparator()
    ins = tb.addAction('Insert')
    ins.setCheckable(True)
    ins.setToolTip('Click a drawn line to add a corner on it, then click where that corner goes')
    acts['Insert'] = ins
    tb.addWidget(QtGui.QLabel(' Type: '))
    typ = QtGui.QLineEdit()
    typ.setPlaceholderText('40<90  or  @20,10')
    typ.setToolTip('Next point by typing, then Enter (mm on the screen plane):\n'
                   '40<90 = 40 long at 90 deg (0 = right, 90 = up)\n@20,10 = 20 right, 10 up\n40 = 40 toward the mouse')
    typ.setMaximumWidth(120)

    def typed():
        if _active[0] is not None:
            if _active[0].typed(typ.text()):
                typ.clear()
        else:
            LC.info('3D Section', 'Start 3D Section (or Edit Lines) first, click the first point, then type.')
    typ.returnPressed.connect(typed)
    tb.addWidget(typ)
    for txt, tip, key in (('Next Snap', 'Another snap point near the mouse: other edge, point behind (N or Tab)', 'next_snap'),
                          ('End Line', 'Stop this line; the next click starts a new line anywhere (right-click)', 'end_line'),
                          ('Back', 'Remove the last point; with no line open, reopen the last line (Backspace)', 'back'),
                          ('Finish', 'Check the lines are one joined path and cut (Enter)', 'finish'),
                          ('Cancel', 'Stop drawing (Esc)', 'cancel')):
        a = tb.addAction(txt)
        a.setToolTip(tip)
        a.triggered.connect(lambda checked=False, k=key: _active[0] and getattr(_active[0], k)())
    tb.addSeparator()
    for txt, tip, fn in (('Edit Lines', 'Open the lines of this cut again (add / insert corners), Finish re-cuts', _do_edit),
                         ('Move Piece', 'Click a piece, then this: drag it anywhere', _do_move),
                         ('Cut Face to Me', 'One click: turn the piece(s) so the cut face looks straight at you (click one piece first, or all turn)', _do_face_me),
                         ('Rotate Pieces', 'Turn pieces about any axis by any degree (screen, X, Y, Z or your own)', _do_rotate),
                         ('Move Exact', 'Move pieces an exact distance along X, Y, Z, the screen or a picked edge', _do_move_exact),
                         ('Spread', 'Move the pieces apart to see inside', _do_spread),
                         ('Undo Section', 'Remove the cut, show the full part again', _do_undo),
                         ('Keep Pieces', 'Keep the pieces as fixed parts in this file', _do_keep),
                         ('Pieces to New File', 'Save the pieces in a new FreeCAD file', _do_newfile),
                         ('Section Face', 'Show / hide the cut surface with hatch lines in the 3D model (toggle)', _do_face),
                         ('Hatch', 'Hatch by material (cast iron, steel, bronze, aluminium), spacing and angle', _do_hatch),
                         ('Face to Drawing', 'Put the section face with hatch on the drawing page (stepped cuts unfolded)', _do_drawing),
                         ('Export Page', 'Drawing page to PDF, DXF or SVG, or print it', _do_export)):
        a = tb.addAction(txt)
        a.setToolTip(tip)
        a.triggered.connect(_sec_action(fn))
    cl = tb.addAction('Close bar')
    cl.triggered.connect(tb.hide)
    _bar.update(tb=tb, acts=acts, grid=grid)
    try:
        tb.show()
        LC.install_toolbar_fit(mw)
        LC.fit_toolbar(tb, mw.width() - 16)
    except Exception as e:
        LC.log('section bar fit: %s' % e)
    return tb


class Drawer:
    PIX = 15  # snap radius on screen

    def __init__(self, obj, pts=None, d=None, replace=None):
        import FreeCADGui as Gui
        from pivy import coin
        self.coin = coin
        self.obj = obj
        self.doc = obj.Document
        self.view = Gui.ActiveDocument.ActiveView
        if not hasattr(self.view, 'getViewDirection'):
            raise RuntimeError('click on the 3D tab first, then press 3D Section.')
        d = App.Vector(d) if d is not None else App.Vector(self.view.getViewDirection())
        d.normalize()
        self.replace = replace
        self.d = d
        self.c = obj.Shape.BoundBox.Center
        rot = self.view.getCameraOrientation()
        self.u = rot.multVec(App.Vector(1, 0, 0))
        self.v = rot.multVec(App.Vector(0, 1, 0))
        self.done = []  # lines already ended with right-click
        self.pts = [App.Vector(q) for q in (pts or [])]  # line being drawn
        self.ins = None  # (line, index) of a corner being placed (Insert)
        self.cur = None
        self.err = None
        self.hit = None  # (kind, edge index, number, of)
        self.last_xy = None
        self.cyc, self.cyc_xy = 0, None
        self._cam = None
        self.snapdata = SnapData(self._snap_shapes())
        self._build_preview()
        self.cbs = [
            (coin.SoLocation2Event.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoLocation2Event.getClassTypeId(), self.on_move)),
            (coin.SoMouseButtonEvent.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoMouseButtonEvent.getClassTypeId(), self.on_click)),
            (coin.SoKeyboardEvent.getClassTypeId(),
             self.view.addEventCallbackPivy(coin.SoKeyboardEvent.getClassTypeId(), self.on_key))]
        snap_bar().show()
        _active[0] = self
        self._msg('click points (snaps work on every edge of the model, N or Tab = next snap). '
                  'Right-click = end this line, then start the next one anywhere. Enter / Finish = cut.')

    def _snap_shapes(self):
        shapes = []
        try:
            shapes.append(Part.getShape(self.obj))
        except Exception:
            shapes.append(self.obj.Shape)
        for o in self.doc.Objects:
            try:
                if o is self.obj or o.Name.startswith('LineSection') or not o.isDerivedFrom('Part::Feature'):
                    continue
                if not o.ViewObject.Visibility or o.Shape.isNull():
                    continue
                if o.getParentGeoFeatureGroup() is self.obj:
                    continue
                shapes.append(o.Shape)
            except Exception:
                pass
        return shapes

    def _msg(self, text):
        try:
            _mw().statusBar().showMessage('3D Section: ' + text)
        except Exception:
            pass

    # preview in the 3D view (drawn on top)
    def _build_preview(self):
        coin = self.coin
        self.root = coin.SoAnnotation()

        def group(rgb, width, marker=None, pattern=None):
            sep = coin.SoSeparator()
            st = coin.SoDrawStyle()
            st.lineWidth = width
            st.pointSize = 9
            if pattern:
                st.linePattern = pattern
            col = coin.SoBaseColor()
            col.rgb = rgb
            co = coin.SoCoordinate3()
            if marker:
                shp = coin.SoMarkerSet()
                try:
                    shp.markerIndex = getattr(coin.SoMarkerSet, marker)
                except Exception:
                    pass
            else:
                shp = coin.SoLineSet()
            for n in (st, col, co, shp):
                sep.addChild(n)
            self.root.addChild(sep)
            return co, shp
        self.hco, self.hls = group((0.0, 0.85, 1.0), 4)  # snapped edge
        self.coords, self.lines = group((1.0, 0.5, 0.0), 3)  # drawn lines
        self.gco, self.gls = group((0.1, 1.0, 0.2), 1, pattern=0xF0F0)  # ortho guide
        self.mco, self.mk = group((0.1, 1.0, 0.2), 1, 'CIRCLE_LINE_9_9')  # snap marker
        self.eco, self.emk = group((1.0, 0.0, 0.0), 1, 'CROSS_9_9')  # problem point
        self.guide = None
        self.view.getSceneGraph().addChild(self.root)
        self._refresh()

    @staticmethod
    def _set(co, ls, lines):
        lines = [l for l in lines if len(l) >= 2]
        flat = [(q.x, q.y, q.z) for l in lines for q in l]
        co.point.setValues(0, len(flat), flat)
        co.point.setNum(len(flat))
        if lines:
            ls.numVertices.setValues(0, len(lines), [len(l) for l in lines])
            ls.numVertices.setNum(len(lines))
        else:
            ls.numVertices.setValue(0)

    @staticmethod
    def _mark(co, q):
        if q is None:
            co.point.setNum(0)
        else:
            co.point.setValues(0, 1, [(q.x, q.y, q.z)])
            co.point.setNum(1)

    def _refresh(self):
        self._set(self.gco, self.gls, [list(self.guide)] if self.guide else [])
        cur = list(self.pts)
        if self.cur is not None and self.ins is None and cur:
            cur.append(self.cur)
        self._set(self.coords, self.lines, [list(c) for c in self.done] + [cur])
        hl = []
        if self.hit is not None and self.hit[1] >= 0:
            hl = [self.snapdata.polys[self.hit[1]]]
        self._set(self.hco, self.hls, hl)
        self._mark(self.mco, self.cur)
        self._mark(self.eco, self.err)

    def _flat(self, q):
        return q - self.d * ((q - self.c).dot(self.d))

    def _scr(self, q):
        try:
            s = self.view.getPointOnScreen(q)
            return App.Vector(s[0], s[1], 0)
        except Exception:
            return None

    def _proj(self, q):
        try:
            s = self.view.getPointOnScreen(q)
            return (s[0], s[1])
        except Exception:
            return None

    def _project(self):
        """Snap points to the screen again only when the camera moved."""
        key = []
        for q in (self.c, self.c + self.u * 10, self.c + self.v * 10, self.c + self.d * 10):
            s = self._proj(q)
            key.append(None if s is None else (round(s[0], 2), round(s[1], 2)))
        key = tuple(key)
        if key != self._cam:
            self.snapdata.project(self._proj)
            self._cam = key

    def _ref(self):
        """The point the line is drawn from (for Ortho and Tangent)."""
        if self.ins is not None:
            lst, i = self.ins
            return lst[i - 1] if i > 0 else None
        return self.pts[-1] if self.pts else None

    def _drawn(self):
        out = []
        for lst in self.done + [self.pts]:
            for k, q in enumerate(lst):
                if self.ins is not None and lst is self.ins[0] and k == self.ins[1]:
                    continue
                out.append(q)
        return out

    def snap(self, x, y):
        acts = _bar['acts']
        free = acts['Free'].isChecked()
        on = dict((n, acts[n].isChecked() and not free)
                  for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent'))
        raw = self._flat(App.Vector(self.view.getPoint(x, y)))
        ref = self._ref()
        q = None
        self.hit = None
        if not free and any(on.values()):
            self._project()
            cands = self.snapdata.candidates((x, y), on, self.PIX, self._proj, self._drawn(), ref)
            if cands:
                if self.cyc_xy is None or abs(x - self.cyc_xy[0]) + abs(y - self.cyc_xy[1]) > 6:
                    self.cyc, self.cyc_xy = 0, None
                k = self.cyc % len(cands)
                kind, q, ei = cands[k]
                self.hit = (kind, ei, k + 1, len(cands))
        snapped = q is not None
        if q is None:
            q = raw
            if acts['Grid'].isChecked():
                g = _bar['grid'].value()
                a = round((q - self.c).dot(self.u) / g) * g
                b = round((q - self.c).dot(self.v) / g) * g
                q = self.c + self.u * a + self.v * b
        q = self._flat(q)
        self.guide = None
        if acts['Ortho'].isChecked() and ref is not None:
            p0 = ref
            dr = raw - p0
            # direction (across / up) follows the mouse, not the snapped point,
            # so a snap off the line only sets how far the straight line goes
            if not snapped or getattr(self, 'axis', None) is None:
                self.axis = 'u' if abs(dr.dot(self.u)) >= abs(dr.dot(self.v)) else 'v'
            ax = self.u if self.axis == 'u' else self.v
            q2 = p0 + ax * (q - p0).dot(ax)
            if snapped and (q2 - q).Length > 1e-6:
                self.guide = (q, q2)  # dashed helper line from the snap to the stop point
            q = q2
        if self.hit:
            kind, ei, k, n = self.hit
            self._msg('snap %s%s. Right-click = end line, Enter = cut, Backspace = back.'
                      % (kind, ('  (%d of %d, N or Tab = next)' % (k, n)) if n > 1 else ''))
        return q

    def _place(self):
        if self.last_xy is None:
            return
        self.cur = self.snap(*self.last_xy)
        if self.ins is not None:
            lst, i = self.ins
            lst[i] = self.cur
        self._refresh()

    def next_snap(self):
        """Step to the next snap point under the mouse (another edge, a point behind, ...)."""
        if self.last_xy is None:
            return
        self.cyc += 1
        self.cyc_xy = self.last_xy
        self._place()

    def on_move(self, cb):
        try:
            pos = cb.getEvent().getPosition()
            self.last_xy = (pos[0], pos[1])
            self._place()
        except Exception as e:
            LC.log('3D Section move: %s' % e)

    def on_click(self, cb):
        ev = cb.getEvent()
        coin = self.coin
        if ev.getState() != coin.SoMouseButtonEvent.DOWN:
            return
        b = ev.getButton()
        if b == coin.SoMouseButtonEvent.BUTTON1:
            pos = ev.getPosition()
            try:
                self.last_xy = (pos[0], pos[1])
                q = self.snap(pos[0], pos[1])
                if self.ins is not None:
                    lst, i = self.ins
                    lst[i] = q
                    self.ins = None
                elif _bar['acts']['Insert'].isChecked() and self._lines_count() > 0:
                    hit = self._seg_at(pos[0], pos[1])
                    if hit is not None:
                        lst, i = hit
                        lst.insert(i + 1, q)
                        self.ins = (lst, i + 1)
                    else:
                        self._msg('Insert: click ON a drawn line to add a corner to it.')
                else:
                    if not self.pts and self.done:
                        self._msg('new line started. Right-click = end it, Enter = cut.')
                    self.pts.append(q)
                self.err = None
                self._refresh()
            except Exception as e:
                LC.log('3D Section click: %s' % e)
            cb.setHandled()
        elif b == coin.SoMouseButtonEvent.BUTTON2:
            cb.setHandled()
            from PySide import QtCore
            QtCore.QTimer.singleShot(0, self.end_line)

    def on_key(self, cb):
        ev = cb.getEvent()
        coin = self.coin
        if ev.getState() != coin.SoButtonEvent.DOWN:
            return
        k = ev.getKey()
        from PySide import QtCore
        if k == coin.SoKeyboardEvent.ESCAPE:
            cb.setHandled()
            QtCore.QTimer.singleShot(0, self.cancel)
        elif k in (coin.SoKeyboardEvent.RETURN, coin.SoKeyboardEvent.ENTER):
            cb.setHandled()
            QtCore.QTimer.singleShot(0, self.finish)
        elif k == coin.SoKeyboardEvent.BACKSPACE:
            cb.setHandled()
            self.back()
        elif k in (coin.SoKeyboardEvent.TAB, coin.SoKeyboardEvent.N):
            cb.setHandled()
            self.next_snap()

    def _lines_count(self):
        return sum(1 for l in self.done + [self.pts] if len(l) >= 2)

    def _seg_at(self, x, y):
        m = App.Vector(x, y, 0)
        best, bd = None, self.PIX
        for lst in self.done + [self.pts]:
            for i in range(len(lst) - 1):
                a, b = self._scr(lst[i]), self._scr(lst[i + 1])
                if a is None or b is None:
                    continue
                ab = b - a
                L2 = ab.dot(ab)
                t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, (m - a).dot(ab) / L2))
                dd = (a + ab * t - m).Length
                if dd < bd:
                    best, bd = (lst, i), dd
        return best

    def _show_err(self, e):
        self.err = getattr(e, 'pt', None)
        self._refresh()
        LC.info('3D Section - please correct the lines',
                '%s\n\nThe red cross shows where.\nBackspace removes the last point (when no line is open it reopens '
                'the last line). Insert lets you add / move a corner. Esc cancels.' % e)

    def typed(self, text):
        """Add the next point from typed text (length<angle or @dx,dy)."""
        try:
            last = self.pts[-1] if self.pts else None
            q = typed_point(text, last, self.u, self.v, self.cur)
            self.pts.append(self._flat(q))
            self.err = None
            self._refresh()
            self._msg('point typed. Type the next one, click, right-click = end line, Enter = cut.')
            return True
        except Exception as e:
            LC.info('3D Section - typed point', str(e))
            return False

    def end_line(self):
        """Right-click: stop this line. The next click starts a new line anywhere."""
        if _active[0] is not self or self.ins is not None:
            return
        if len(self.pts) >= 2:
            try:
                check_chains(self.done + [self.pts], self.d, joined=False)
            except ChainError as e:
                self._show_err(e)
                return
            self.done.append(self.pts)
            self.pts = []
            self.cur = None
            self._refresh()
            self._msg('line ended. Click anywhere to start the next line (join it on a free end with End snap), '
                      'Enter / Finish = cut.')
        elif len(self.pts) == 1:
            self.pts = []
            self._refresh()
            self._msg('single point removed. Click to start a line, Enter / Finish = cut.')
        else:
            self._msg('no line open. Click to start a new line, or press Enter / Finish to cut.')

    def back(self):
        if self.ins is not None:
            lst, i = self.ins
            lst.pop(i)
            self.ins = None
        elif self.pts:
            self.pts.pop()
        elif self.done:
            self.pts = self.done.pop()  # reopen the last line
            self._msg('last line reopened: continue it, or Backspace again to remove its points.')
        self.err = None
        self._refresh()

    def _stop(self):
        for t, h in self.cbs:
            try:
                self.view.removeEventCallbackPivy(t, h)
            except Exception:
                pass
        self.cbs = []
        try:
            self.view.getSceneGraph().removeChild(self.root)
        except Exception:
            pass
        _active[0] = None
        try:
            _mw().statusBar().clearMessage()
        except Exception:
            pass

    def cancel(self):
        self._stop()

    def finish(self):
        if _active[0] is not self:
            return
        self.ins = None
        chains = [list(c) for c in self.done] + ([list(self.pts)] if len(self.pts) >= 2 else [])
        if not chains:
            LC.info('3D Section', 'Click at least 2 points across the part, then Enter or Finish.')
            return
        try:
            pts = check_chains(chains, self.d, joined=True)
        except ChainError as e:
            self._show_err(e)
            return
        self._stop()
        try:
            self.doc.openTransaction('3D Section by lines')
            try:
                keepf = None
                if self.replace is not None and self.doc.getObject(self.replace.Name):
                    keepf = _face_state(self.replace)
                    undo(self.replace)
                g = make(self.obj, pts, self.d, up=self.v)
                if keepf:
                    _face_restore(g, keepf)
            finally:
                self.doc.commitTransaction()
            try:
                import FreeCADGui as Gui
                for o in g.Group:
                    if hasattr(o, 'Index'):
                        o.ViewObject.show()
                Gui.SendMsgToActiveView('ViewFit')
            except Exception:
                pass
            LC.info('3D Section', 'Done. On the Section bar: Move Piece, Rotate Pieces, Move Exact, Section Face, Hatch, Face to Drawing, Spread, Undo Section, Keep Pieces, Pieces to New File.')
        except Exception as e:
            LC.fail('3D Section', e)


def _face_state(grp):
    try:
        import SectionFace as SF
        f, fl = SF.face_of(grp), SF.face_of(grp, True)
        if f is None and fl is None:
            return None
        src = f or fl
        vis = bool(f.ViewObject.Visibility) if (f is not None and App.GuiUp) else True
        return dict(material=src.Material, spacing=src.Spacing, angle=float(src.HatchAngle),
                    face=f is not None, vis=vis, flat=fl)
    except Exception as e:
        LC.log('face state: %s' % e)
        return None


def _face_restore(g, st):
    import SectionFace as SF
    if st.get('face'):
        SF.make_face(g, st['material'], st['spacing'], st['angle'])
        if App.GuiUp:
            SF.toggle(g, st.get('vis', True))
    fl = st.get('flat')
    if fl is not None and g.Document.getObject(fl.Name):
        fl.Section = g
        fl.Base = g.LiteBase
        fl.touch()
        g.Document.recompute()


def start(obj):
    if _active[0] is not None:
        _active[0].cancel()
    Drawer(_base_of(obj))
