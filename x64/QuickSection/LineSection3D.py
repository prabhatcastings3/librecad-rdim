# -*- coding: utf-8 -*-
# 3D Section by lines (Lite) - Built by A.S.P.
# Draw lines on the 3D view (LibreCAD style snaps on every edge, N / Tab = next snap).
# Right-click ends a line; the next can start anywhere. Finish checks they make one joined path. The chain becomes a
# cutting wall square to the screen. The part is split into pieces you can move and rotate (any axis, any degree).
# Undo Section brings the full part back. Keep Pieces / Pieces to New File keep them fixed.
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


def make(obj, pts, d, name=None):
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
    elif 'left' in n:      # screen left-right: turn about the screen's up axis
        v = App.Vector(view_up or App.Vector(0, 1, 0))
    elif 'up' in n:        # screen up-down: turn about the screen's right axis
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


ROT_AXES = ('Screen (spin flat)', 'Screen left-right', 'Screen up-down', 'X', 'Y', 'Z', 'Custom')


def _view_axes():
    import FreeCADGui as Gui
    try:
        v = Gui.ActiveDocument.ActiveView
        o = v.getCameraOrientation()
        d = v.getViewDirection()
        return App.Vector(d), o.multVec(App.Vector(0, 1, 0)), o.multVec(App.Vector(1, 0, 0))
    except Exception:
        return App.Vector(0, 0, -1), App.Vector(0, 1, 0), App.Vector(1, 0, 0)


def _do_rotate(g):
    """Rotate Pieces panel: any axis, any degree, stays open so you can turn again."""
    from PySide import QtGui
    import FreeCADGui as Gui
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
    ax.addItems(list(ROT_AXES))
    lay.addRow('Axis:', ax)
    cw = QtGui.QWidget()
    ch = QtGui.QHBoxLayout(cw)
    ch.setContentsMargins(0, 0, 0, 0)
    cus = []
    for t, val in (('X', 0.0), ('Y', 0.0), ('Z', 1.0)):
        b = QtGui.QDoubleSpinBox()
        b.setRange(-1e6, 1e6)
        b.setDecimals(3)
        b.setValue(val)
        b.setPrefix(t + ' ')
        ch.addWidget(b)
        cus.append(b)
    cw.setEnabled(False)
    lay.addRow('Custom axis:', cw)
    ax.currentIndexChanged.connect(lambda i: cw.setEnabled(ROT_AXES[i] == 'Custom'))
    ang = QtGui.QDoubleSpinBox()
    ang.setRange(-36000, 36000)
    ang.setDecimals(3)
    ang.setValue(90.0)
    ang.setSuffix(' deg')
    ang.setToolTip('Any degree. Minus turns the other way.')
    lay.addRow('Angle:', ang)
    pw = QtGui.QWidget()
    ph = QtGui.QHBoxLayout(pw)
    ph.setContentsMargins(0, 0, 0, 0)
    for v in (5, 15, 30, 45, 90, 180):
        b = QtGui.QPushButton(str(v))
        b.setMaximumWidth(40)
        b.clicked.connect(lambda checked=False, v=v: ang.setValue(v))
        ph.addWidget(b)
    lay.addRow('Quick:', pw)
    ab = QtGui.QComboBox()
    ab.addItems(['Each piece about its own centre', 'All together about their common centre'])
    lay.addRow('Turn about:', ab)
    bw = QtGui.QWidget()
    bh = QtGui.QHBoxLayout(bw)
    bh.setContentsMargins(0, 0, 0, 0)
    bt = {}
    for t in ('Turn', 'Turn back', 'Reset', 'Close'):
        bt[t] = QtGui.QPushButton(t)
        bh.addWidget(bt[t])
    lay.addRow(bw)
    bt['Turn'].setToolTip('Turn by the angle (click again to keep turning)')
    bt['Turn back'].setToolTip('Turn the other way by the angle')
    bt['Reset'].setToolTip('Put the pieces back where they were cut (no move, no turn)')

    def targets():
        grp = _current_section() or g
        if grp is None or grp.Document is None:
            raise RuntimeError('the 3D Section is gone.')
        ps = pieces(grp)
        if who.currentIndex() == 1:
            return grp, ps
        sel = [o for o in Gui.Selection.getSelection() if o in ps]
        if not sel:
            raise RuntimeError('click one or more pieces first (Ctrl+click for more), or choose "All pieces".')
        return grp, sel

    def turn(sign):
        try:
            grp, objs = targets()
            d, up, right = _view_axes()
            axis = axis_vector(ax.currentText(), d, up, right, [b.value() for b in cus])
            grp.Document.openTransaction('Rotate pieces')
            rotate_pieces(grp, objs, axis, sign * ang.value(), 'piece' if ab.currentIndex() == 0 else 'all')
            grp.Document.commitTransaction()
        except Exception as e:
            LC.info('Rotate Pieces', str(e))

    def reset():
        try:
            grp, objs = targets()
            grp.Document.openTransaction('Reset pieces')
            reset_pieces(grp, objs)
            grp.Document.commitTransaction()
        except Exception as e:
            LC.info('Rotate Pieces', str(e))
    bt['Turn'].clicked.connect(lambda: turn(1))
    bt['Turn back'].clicked.connect(lambda: turn(-1))
    bt['Reset'].clicked.connect(reset)
    bt['Close'].clicked.connect(dlg.close)
    bt['Turn'].setDefault(True)
    _bar['rot'] = dlg
    dlg.show()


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
                         ('Rotate Pieces', 'Turn pieces about any axis by any degree (screen, X, Y, Z or your own)', _do_rotate),
                         ('Spread', 'Move the pieces apart to see inside', _do_spread),
                         ('Undo Section', 'Remove the cut, show the full part again', _do_undo),
                         ('Keep Pieces', 'Keep the pieces as fixed parts in this file', _do_keep),
                         ('Pieces to New File', 'Save the pieces in a new FreeCAD file', _do_newfile)):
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
                if self.replace is not None and self.doc.getObject(self.replace.Name):
                    undo(self.replace)
                g = make(self.obj, pts, self.d)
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
            LC.info('3D Section', 'Done. On the Section bar: Move Piece, Rotate Pieces, Spread, Undo Section, Keep Pieces, Pieces to New File.')
        except Exception as e:
            LC.fail('3D Section', e)


def start(obj):
    if _active[0] is not None:
        _active[0].cancel()
    Drawer(_base_of(obj))
