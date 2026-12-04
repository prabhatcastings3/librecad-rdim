# -*- coding: utf-8 -*-
# Minimal vector PDF reader (pure Python) - Built by A.S.P.
# Reads stroked lines and curves from a CAD-exported PDF page.
# Skips text, filled shapes (arrows), dashed lines (hidden / centre lines), images.
import re
import zlib

WS = b' \t\r\n\x00\x0c'
DELIM = b'()<>[]{}/%'


class Ref(object):
    def __init__(self, n):
        self.n = n


class Name(str):
    pass


class Op(str):
    pass


def _tokens(data, i=0):
    n = len(data)
    while i < n:
        c = data[i:i + 1]
        if c in WS and c != b'':
            i += 1
            continue
        if c == b'%':
            while i < n and data[i:i + 1] not in b'\r\n':
                i += 1
            continue
        if c == b'/':
            j = i + 1
            while j < n and data[j:j + 1] not in WS and data[j:j + 1] not in DELIM:
                j += 1
            yield Name(data[i + 1:j].decode('latin-1')), j
            i = j
            continue
        if c == b'(':
            depth, j = 1, i + 1
            while j < n and depth:
                ch = data[j:j + 1]
                if ch == b'\\':
                    j += 2
                    continue
                if ch == b'(':
                    depth += 1
                elif ch == b')':
                    depth -= 1
                j += 1
            yield ('str', data[i + 1:j - 1]), j
            i = j
            continue
        if data[i:i + 2] in (b'<<', b'>>'):
            yield Op(data[i:i + 2].decode()), i + 2
            i += 2
            continue
        if c == b'<':
            j = data.find(b'>', i)
            yield ('str', data[i + 1:j]), j + 1
            i = j + 1
            continue
        if c in b'[]{}':
            yield Op(c.decode()), i + 1
            i += 1
            continue
        j = i
        while j < n and data[j:j + 1] not in WS and data[j:j + 1] not in DELIM:
            j += 1
        if j == i:
            j = i + 1
        w = data[i:j]
        try:
            v = float(w) if (b'.' in w or b'e' in w.lower()) else int(w)
            yield v, j
        except ValueError:
            yield Op(w.decode('latin-1')), j
        i = j


def _parse(tok):
    """Parse one object from a token iterator yielding (value, pos)."""
    t, p = next(tok)
    return _build(t, tok)


def _build(t, tok):
    if t == '<<':
        d = {}
        while True:
            k, p = next(tok)
            if k == '>>':
                return d
            d[k] = _parse_val(tok)
    if t == '[':
        a = []
        while True:
            v, p = next(tok)
            if v == ']':
                return a
            a.append(_build(v, tok))
            _fix_refs(a)
    return t


def _parse_val(tok):
    v = _build(next(tok)[0], tok)
    return v


def _fix_refs(a):
    if len(a) >= 3 and a[-1] == 'R' and isinstance(a[-2], int) and isinstance(a[-3], int):
        n = a[-3]
        del a[-3:]
        a.append(Ref(n))


class Pdf(object):
    def __init__(self, data):
        self.data = data
        self.objs = {}
        for m in re.finditer(rb'(\d+)\s+(\d+)\s+obj\b', data):
            self.objs.setdefault(int(m.group(1)), m.end())
        self.cache = {}
        self._objstm()

    def _read_at(self, pos):
        tok = _tokens(self.data, pos)
        items = []
        while True:
            v, p = next(tok)
            if v == 'endobj' or v == 'stream':
                break
            if v == 'R' and len(items) >= 2 and isinstance(items[-1], int) and isinstance(items[-2], int):
                n = items[-2]
                items = items[:-2] + [Ref(n)]
                continue
            items.append(_build(v, _RefTok(tok)))
            if isinstance(items[-1], dict) or len(items) > 3:
                pass
        obj = items[0] if items else None
        if v == 'stream' and isinstance(obj, dict):
            s = p
            if self.data[s:s + 2] == b'\r\n':
                s += 2
            elif self.data[s:s + 1] in b'\r\n':
                s += 1
            L = self.get(obj.get('Length'))
            if isinstance(L, int) and self.data[s + L:s + L + 30].find(b'endstream') >= 0:
                raw = self.data[s:s + L]
            else:
                raw = self.data[s:self.data.find(b'endstream', s)]
            obj = dict(obj)
            obj['__stream__'] = raw
        return obj

    def get(self, o):
        if isinstance(o, Ref):
            n = o.n
            if n not in self.cache:
                if n in self.objs and isinstance(self.objs[n], int):
                    self.cache[n] = self._read_at(self.objs[n])
                elif n in self.objs:
                    self.cache[n] = self.objs[n][0]
                else:
                    self.cache[n] = None
            return self.cache[n]
        return o

    def stream(self, o):
        o = self.get(o)
        raw = o.get('__stream__', b'')
        f = self.get(o.get('Filter'))
        fl = f if isinstance(f, list) else ([f] if f else [])
        for x in fl:
            if x == 'FlateDecode':
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    raw = zlib.decompressobj().decompress(raw)
            else:
                return b''
        return raw

    def _objstm(self):
        for n in list(self.objs):
            pos = self.objs[n]
            if not isinstance(pos, int) or self.data.find(b'/ObjStm', pos, pos + 300) < 0:
                continue
            try:
                o = self.get(Ref(n))
                s = self.stream(Ref(n))
                N, first = self.get(o['N']), self.get(o['First'])
                hdr = [int(x) for x in s[:first].split()]
                for k in range(N):
                    num, off = hdr[2 * k], hdr[2 * k + 1]
                    if num in self.objs and isinstance(self.objs[num], int):
                        continue
                    tok = _RefTok(_tokens(s, first + off))
                    self.objs[num] = (_build(next(tok)[0], tok),)
            except Exception:
                pass

    def pages(self):
        out = []
        for n in sorted(self.objs):
            try:
                o = self.get(Ref(n))
            except Exception:
                continue
            if isinstance(o, dict) and o.get('Type') == 'Page':
                out.append(o)
        return out


class _RefTok(object):
    """Token iterator that folds 'a b R' into Ref."""

    def __init__(self, tok):
        self.tok = tok
        self.buf = []

    def __iter__(self):
        return self

    def _pull(self):
        if self.buf:
            return self.buf.pop(0)
        return next(self.tok)

    def __next__(self):
        a = self._pull()
        if isinstance(a[0], int) and not isinstance(a[0], bool):
            b = self._pull()
            if isinstance(b[0], int):
                c = self._pull()
                if c[0] == 'R':
                    return Ref(a[0]), c[1]
                self.buf = [b, c] + self.buf
            else:
                self.buf = [b] + self.buf
        return a

    next = __next__


def _mul(a, b):
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def _resources(pdf, page):
    r = pdf.get(page.get('Resources'))
    p = page
    while r is None and p is not None and p.get('Parent') is not None:
        p = pdf.get(p.get('Parent'))
        r = pdf.get(p.get('Resources')) if p else None
    return r or {}


def read_page(data, page_no=1):
    """Returns (paths, (w, h)). Each path: list of segments ('L', p0, p1) or ('C', p0, p1, p2, p3), in pt."""
    pdf = Pdf(data)
    pages = pdf.pages()
    if not pages:
        raise RuntimeError('No pages found in PDF')
    page = pages[max(0, min(page_no, len(pages)) - 1)]
    mb = [float(pdf.get(x)) for x in pdf.get(page.get('MediaBox', [0, 0, 595, 842]))]
    cont = pdf.get(page.get('Contents'))
    streams = cont if isinstance(cont, list) else [page.get('Contents')]
    content = b'\n'.join(pdf.stream(s) for s in streams)
    paths = []
    _run(pdf, content, _resources(pdf, page), [1, 0, 0, 1, 0, 0], paths, 0)
    return paths, (mb[2] - mb[0], mb[3] - mb[1])


def _run(pdf, content, res, ctm0, paths, depth):
    st = []
    ctm = list(ctm0)
    dash = False
    cur = []          # current path: list of subpaths
    sub = None
    start = pos = None
    stack = []
    in_text = False

    def T(x, y):
        return (ctm[0] * x + ctm[2] * y + ctm[4], ctm[1] * x + ctm[3] * y + ctm[5])

    tok = _tokens(content)
    for v, p in tok:
        if not isinstance(v, Op) or v in ('[', ']', '<<', '>>'):
            if v == '[':
                stack.append(_build(v, tok))
            elif v == '<<':
                stack.append(_build(v, tok))
            else:
                stack.append(v)
            continue
        a = stack
        stack = []
        try:
            if v == 'BT':
                in_text = True
            elif v == 'ET':
                in_text = False
            elif in_text:
                pass
            elif v == 'q':
                st.append((list(ctm), dash))
            elif v == 'Q':
                if st:
                    ctm, dash = st.pop()
            elif v == 'cm':
                ctm = _mul([float(x) for x in a[-6:]], ctm)
            elif v == 'd':
                arr = a[0] if a and isinstance(a[0], list) else []
                dash = any(float(x) > 0 for x in arr)
            elif v == 'm':
                sub = []
                cur.append(sub)
                start = pos = T(float(a[-2]), float(a[-1]))
            elif v == 'l' and sub is not None:
                q = T(float(a[-2]), float(a[-1]))
                sub.append(('L', pos, q))
                pos = q
            elif v in ('c', 'v', 'y') and sub is not None:
                n = [float(x) for x in a]
                if v == 'c':
                    p1, p2, p3 = T(n[0], n[1]), T(n[2], n[3]), T(n[4], n[5])
                elif v == 'v':
                    p1, p2, p3 = pos, T(n[0], n[1]), T(n[2], n[3])
                else:
                    p1, p2, p3 = T(n[0], n[1]), T(n[2], n[3]), T(n[2], n[3])
                sub.append(('C', pos, p1, p2, p3))
                pos = p3
            elif v == 'h' and sub is not None:
                if pos != start:
                    sub.append(('L', pos, start))
                pos = start
            elif v == 're':
                x, y, w, h = [float(t) for t in a[-4:]]
                c = [T(x, y), T(x + w, y), T(x + w, y + h), T(x, y + h)]
                cur.append([('L', c[i], c[(i + 1) % 4]) for i in range(4)])
                sub = None
            elif v in ('S', 's', 'B', 'B*', 'b', 'b*'):
                if v in ('s', 'b', 'b*'):
                    for sp in cur:
                        if sp and sp[0][1] != sp[-1][-1]:
                            sp.append(('L', sp[-1][-1], sp[0][1]))
                if not dash:
                    paths.extend(sp for sp in cur if sp)
                cur, sub = [], None
            elif v in ('f', 'F', 'f*', 'n'):
                cur, sub = [], None
            elif v == 'Do' and depth < 5:
                xo = pdf.get(pdf.get(res.get('XObject', {})).get(a[-1]))
                if isinstance(xo, dict) and xo.get('Subtype') == 'Form':
                    m = [float(t) for t in pdf.get(xo.get('Matrix', [1, 0, 0, 1, 0, 0]))]
                    r2 = pdf.get(xo.get('Resources')) or res
                    _run(pdf, pdf.stream_obj(xo) if hasattr(pdf, 'stream_obj') else _stream_of(pdf, xo),
                         r2, _mul(m, ctm), paths, depth + 1)
        except Exception:
            pass


def _stream_of(pdf, o):
    raw = o.get('__stream__', b'')
    f = pdf.get(o.get('Filter'))
    fl = f if isinstance(f, list) else ([f] if f else [])
    for x in fl:
        if x == 'FlateDecode':
            raw = zlib.decompressobj().decompress(raw)
        else:
            return b''
    return raw


def split_views(paths, page_wh, tol=0.6):
    """Group paths into separate views. Returns list of path-lists, biggest first."""
    n = len(paths)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    grid = {}
    for i, sp in enumerate(paths):
        for seg in sp:
            for pt in (seg[1], seg[-1]):
                key = (int(round(pt[0] / tol)), int(round(pt[1] / tol)))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        j = grid.get((key[0] + dx, key[1] + dy))
                        if j is not None:
                            parent[find(i)] = find(j)
                grid[key] = i
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    def bbox(idx):
        xs, ys = [], []
        for i in idx:
            for seg in paths[i]:
                for pt in seg[1:]:
                    xs.append(pt[0])
                    ys.append(pt[1])
        return min(xs), min(ys), max(xs), max(ys)

    cl = [[g, bbox(g)] for g in groups.values()]
    pw, ph = page_wh
    # drop the border / title block frame
    cl = [c for c in cl if (c[1][2] - c[1][0]) * (c[1][3] - c[1][1]) < 0.5 * pw * ph]
    cl.sort(key=lambda c: -(c[1][2] - c[1][0]) * (c[1][3] - c[1][1]))
    out = []
    for g, b in cl:
        host = None
        for o in out:
            ob = o[1]
            if ob[0] - tol <= b[0] and ob[1] - tol <= b[1] and b[2] <= ob[2] + tol and b[3] <= ob[3] + tol:
                host = o
                break
        if host is not None:
            host[0] += g
        else:
            out.append([list(g), b])
    big = max([(b[2] - b[0]) * (b[3] - b[1]) for g, b in out] or [0])
    out = [o for o in out if (o[1][2] - o[1][0]) * (o[1][3] - o[1][1]) > 0.01 * big]
    return [([paths[i] for i in g], b) for g, b in out]
