# -*- coding: utf-8 -*-
# Planar line drawing -> outline + closed islands - Built by A.S.P.
# Works on any 2D line set (PDF, DXF, sketch): splits lines where they cross,
# removes loose ends (centre lines, leaders, dimension lines), then walks the
# line network to find each closed region.
import math
import FreeCAD as App
import Part
from FreeCAD import Vector


def _clean(e, tol=1e-3):
    """Straight curve -> line, round curve -> arc/circle (PDF beziers, splines). Keeps others."""
    try:
        tid = e.Curve.TypeId
    except Exception:
        return e
    if tid in ('Part::GeomLine', 'Part::GeomLineSegment', 'Part::GeomCircle'):
        return e
    pts = e.discretize(9)
    p0, p1 = pts[0], pts[-1]
    flat = lambda p: Vector(p.x, p.y, 0)
    pts = [flat(p) for p in pts]
    p0, p1 = pts[0], pts[-1]
    ch = p1 - p0
    tol = max(tol, e.Length * 1e-4)
    if ch.Length > 1e-9:
        n = Vector(-ch.y, ch.x, 0)
        n.normalize()
        if all(abs((p - p0).dot(n)) <= tol for p in pts):
            return Part.LineSegment(p0, p1).toShape()
    try:
        if e.isClosed():
            arc = Part.Circle(pts[0], pts[3], pts[6])
            c, r = arc.Center, arc.Radius
            if all(abs((p - c).Length - r) <= tol for p in pts):
                return Part.Edge(Part.Circle(Vector(c.x, c.y, 0), Vector(0, 0, 1), r))
            return e
        arc = Part.Arc(pts[0], pts[4], pts[-1])
        c, r = arc.Center, arc.Radius
        if r < 1e6 and all(abs((p - c).Length - r) <= tol for p in pts):
            return arc.toShape()
    except Exception:
        pass
    return e


def _flat_edges(shape):
    out = []
    for e in shape.Edges:
        try:
            if e.Length > 1e-6:
                out.append(_clean(e))
        except Exception:
            pass
    return out


def split_edges(edges, fuzzy=0.01):
    """Split every edge where it touches / crosses another one."""
    if len(edges) < 2:
        return list(edges)
    try:
        res, _ = edges[0].generalFuse(edges[1:], fuzzy)
        out = [e for e in res.Edges if e.Length > 1e-6]
        if out:
            return out
    except Exception:
        pass
    try:
        res = Part.Compound(edges).fuse([])  # no-op fallback
        return [e for e in res.Edges if e.Length > 1e-6]
    except Exception:
        return list(edges)


class Graph(object):
    def __init__(self, edges, tol):
        self.tol = tol
        self.pts = []          # vertex positions
        self.grid = {}
        self.E = []            # (edge, v0, v1)
        for e in edges:
            a = self._vid(e.Vertexes[0].Point)
            b = self._vid(e.Vertexes[-1].Point)
            if a == b and not (len(e.Vertexes) == 1 or e.isClosed()):
                continue
            self.E.append((e, a, b))

    def _vid(self, p):
        g = self.tol
        k = (int(math.floor(p.x / g)), int(math.floor(p.y / g)))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in self.grid.get((k[0] + dx, k[1] + dy), ()):
                    if (self.pts[i] - p).Length <= g:
                        return i
        self.pts.append(Vector(p.x, p.y, 0))
        self.grid.setdefault(k, []).append(len(self.pts) - 1)
        return len(self.pts) - 1

    def prune_loose(self):
        """Remove dangling edges again and again (centre lines, leaders, open text strokes)."""
        alive = [True] * len(self.E)
        while True:
            deg = {}
            for i, (e, a, b) in enumerate(self.E):
                if alive[i]:
                    deg[a] = deg.get(a, 0) + 1
                    deg[b] = deg.get(b, 0) + 1
            gone = 0
            for i, (e, a, b) in enumerate(self.E):
                if alive[i] and a != b and (deg[a] == 1 or deg[b] == 1):
                    alive[i] = False
                    gone += 1
            if not gone:
                break
        self.E = [x for i, x in enumerate(self.E) if alive[i]]

    def components(self):
        par = list(range(len(self.pts)))

        def f(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for e, a, b in self.E:
            par[f(a)] = f(b)
        comp = {}
        for idx, (e, a, b) in enumerate(self.E):
            comp.setdefault(f(a), []).append(idx)
        return list(comp.values())


def _dir_from(e, at_start):
    """Direction leaving the vertex along the edge (uses a point a little way along, so arcs work)."""
    L = e.Length
    d = min(L * 0.02, 0.5)
    try:
        if at_start:
            p0 = e.valueAt(e.FirstParameter)
            p1 = e.valueAt(e.getParameterByLength(d))
        else:
            p0 = e.valueAt(e.LastParameter)
            p1 = e.valueAt(e.getParameterByLength(L - d))
    except Exception:
        p0 = e.Vertexes[0].Point if at_start else e.Vertexes[-1].Point
        p1 = e.Vertexes[-1].Point if at_start else e.Vertexes[0].Point
    v = p1 - p0
    return math.atan2(v.y, v.x)


def _poly(e, forward, n=12):
    try:
        pts = e.discretize(n)
    except Exception:
        pts = [v.Point for v in e.Vertexes]
    return pts if forward else list(reversed(pts))


def _signed_area(pts):
    s = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        s += a.x * b.y - b.x * a.y
    return s / 2.0


def outer_wires(g, idxs):
    """Outer boundary of one connected network (the unbounded-face walk)."""
    # single closed edges (full circles)
    if len(idxs) == 1:
        e = g.E[idxs[0]][0]
        if e.isClosed():
            return Part.Wire([e])
    out = {}
    for i in idxs:
        e, a, b = g.E[i]
        if a == b:
            continue
        out.setdefault(a, []).append((_dir_from(e, True), i, True, b))
        out.setdefault(b, []).append((_dir_from(e, False), i, False, a))
    for v in out:
        out[v].sort(key=lambda t: t[0])
    used = set()
    best = None
    for v0 in out:
        for k0, (ang0, i0, fw0, v1) in enumerate(out[v0]):
            if (i0, fw0) in used:
                continue
            cyc = []
            v, i, fw, nxt = v0, i0, fw0, v1
            ok = True
            for _ in range(len(idxs) * 2 + 5):
                if (i, fw) in used:
                    ok = (i, fw) == (i0, fw0) and len(cyc) > 0
                    break
                used.add((i, fw))
                cyc.append((i, fw))
                # arriving at nxt via edge i; pick next edge turning most to the left (CCW order)
                lst = out[nxt]
                back = [k for k, t in enumerate(lst) if t[1] == i and t[2] != fw]
                if not back:
                    back = [k for k, t in enumerate(lst) if t[1] == i]
                kb = back[0]
                ang, i, fw, n2 = lst[(kb - 1) % len(lst)]
                v, nxt = nxt, n2
            if not ok or not cyc:
                continue
            pts = []
            for (ii, f) in cyc:
                pts += _poly(g.E[ii][0], f)[:-1]
            if len(pts) < 3:
                continue
            ar = _signed_area(pts)
            if best is None or ar < best[0]:
                best = (ar, cyc)
    if best is None or best[0] >= 0:
        return None
    w = None
    try:
        w = Part.Wire(Part.__sortEdges__([g.E[i][0] for i, f in best[1]]))
    except Exception:
        try:
            w = Part.Wire([g.E[i][0] for i, f in best[1]])
        except Exception:
            w = None
    if w is not None and not w.isClosed():
        try:
            w.fix(g.tol, g.tol, g.tol)
        except Exception:
            pass
    if w is not None and w.isClosed():
        return w
    # r24: ends that meet only within the tolerance - rebuild the loop on the shared corner points
    return _snapped_wire(g, best[1])


def _snapped_wire(g, cyc):
    es = []
    for i, fw in cyc:
        e, a, b = g.E[i]
        pa, pb = (g.pts[a], g.pts[b]) if fw else (g.pts[b], g.pts[a])
        if (pa - pb).Length < 1e-9:
            continue
        try:
            tid = e.Curve.TypeId
        except Exception:
            tid = ''
        if 'Line' in tid:
            es.append(Part.LineSegment(pa, pb).toShape())
            continue
        mid = e.valueAt((e.FirstParameter + e.LastParameter) / 2.0)
        mid = Vector(mid.x, mid.y, 0)
        try:
            es.append(Part.Arc(pa, mid, pb).toShape())
        except Exception:
            pts = _poly(e, fw)
            pts[0], pts[-1] = pa, pb
            for k in range(len(pts) - 1):
                if (pts[k] - pts[k + 1]).Length > 1e-9:
                    es.append(Part.LineSegment(pts[k], pts[k + 1]).toShape())
    try:
        w = Part.Wire(es)
        return w if w.isClosed() else None
    except Exception:
        return None


class Regions(object):
    """outline: biggest outer face. islands: closed loops fully inside it (holes / bosses / pockets).
    lines: every split line kept (for reading depths in the other view)."""

    def __init__(self, shape, tol=None):
        edges = _flat_edges(shape)
        if not edges:
            raise RuntimeError('no lines')
        bb = Part.Compound(edges).BoundBox
        size = max(bb.XLength, bb.YLength, 1.0)
        self.tol = tol or max(0.02, size * 2e-4)
        split = split_edges(edges, self.tol / 2.0)
        self.lines = split
        g = Graph(split, self.tol)
        g.prune_loose()
        faces = []
        for comp in g.components():
            w = outer_wires(g, comp)
            if w is None:
                continue
            try:
                f = Part.Face(w)
                if f.Area > 1e-6:
                    faces.append((f.Area, f, w))
            except Exception:
                pass
        if not faces:
            raise RuntimeError('no closed outline found')
        faces.sort(key=lambda t: -t[0])
        self.outline = faces[0][1]
        self.outline_wire = faces[0][2]
        big = faces[0][0]
        self.islands = []
        self.skipped = 0
        for ar, f, w in faces[1:]:
            c = f.CenterOfMass
            inside = self.outline.isInside(c, self.tol, True)
            if inside and ar > big * 1e-5:
                self.islands.append(f)
            else:
                self.skipped += 1
        # full circles drawn as one curve are always islands (even when a centre line touches them)
        for e in edges:
            try:
                if e.isClosed() and 'Circle' in e.Curve.TypeId:
                    c, r = e.Curve.Center, e.Curve.Radius
                    if not self.outline.isInside(Vector(c.x, c.y, 0), self.tol, True):
                        continue
                    dup = False
                    for f in self.islands:
                        bb = f.optimalBoundingBox()
                        if abs(bb.XLength / 2 - r) < self.tol * 3 and (bb.Center - Vector(c.x, c.y, bb.Center.z)).Length < self.tol * 3:
                            dup = True
                            break
                    if not dup and abs(self.outline.BoundBox.XLength / 2 - r) > self.tol * 3:
                        self.islands.append(Part.Face(Part.Wire([e])))
            except Exception:
                pass
        # nested islands (counterbores) keep their own entry; sort big to small
        self.islands.sort(key=lambda f: -f.Area)
