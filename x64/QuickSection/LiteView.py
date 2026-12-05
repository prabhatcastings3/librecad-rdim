# New View (Lite): TechDraw view in the same direction you look at the 3D model.
import FreeCAD as App
import FreeCADGui as Gui


def _camera(gdoc):
    views = []
    try:
        views = gdoc.mdiViewsOfType('Gui::View3DInventor')
    except Exception:
        pass
    if not views:
        try:
            views = [gdoc.activeView()]
        except Exception:
            views = []
    for v in views:
        try:
            d = v.getViewDirection()
            r = v.getCameraOrientation().multVec(App.Vector(1, 0, 0))
            return App.Vector(d), App.Vector(r)
        except Exception:
            continue
    return None


def _sources(doc):
    out = []
    for o in Gui.Selection.getSelection():
        if o.TypeId.startswith('TechDraw::'):
            continue
        if hasattr(o, 'Shape') and not o.Shape.isNull():
            try:
                b = o.getParentGeoFeatureGroup()
                if b is not None and b.TypeId == 'PartDesign::Body':
                    o = b
            except Exception:
                pass
            if o not in out:
                out.append(o)
    if out:
        return out
    for o in doc.Objects:
        if o.TypeId == 'PartDesign::Body' and o.Shape.Solids:
            try:
                if o.ViewObject.Visibility:
                    out.append(o)
            except Exception:
                out.append(o)
    if not out:
        for o in doc.Objects:
            if hasattr(o, 'Shape') and not o.Shape.isNull() and o.Shape.Solids and not o.InList:
                out.append(o)
    return out


def find_template():
    import os, glob
    for root in (App.getResourceDir(), App.getHomePath(), os.path.join(App.getHomePath(), 'share')):
        for pat in ('Mod/TechDraw/Templates/**/A4_Landscape*.svg', 'Mod/TechDraw/Templates/**/*A4*.svg'):
            hits = sorted(glob.glob(os.path.join(root, pat), recursive=True))
            if hits:
                return hits[0]
    return ''


def _page(doc):
    for o in Gui.Selection.getSelection():
        if o.TypeId == 'TechDraw::DrawPage':
            return o
    pages = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawPage']
    if len(pages) == 1:
        return pages[0]
    if not pages:
        p = doc.addObject('TechDraw::DrawPage', 'Page')
        t = doc.addObject('TechDraw::DrawSVGTemplate', 'Template')
        f = find_template()
        if f:
            try:
                t.Template = f
            except Exception:
                pass
        p.Template = t
        return p
    try:
        mdi = Gui.getMainWindow().centralWidget().activeSubWindow()
        name = mdi.windowTitle() if mdi else ''
        for p in pages:
            if p.Label and p.Label in name:
                return p
    except Exception:
        pass
    return pages[-1]


def make(doc, srcs, page, direction, xdir):
    w = h = 0.0
    try:
        w = float(page.Template.Width)
        h = float(page.Template.Height)
    except Exception:
        pass
    v = doc.addObject('TechDraw::DrawViewPart', 'View')
    v.Source = srcs
    v.Direction = direction
    v.XDirection = xdir
    try:
        v.ScaleType = 'Automatic' if w > 1 and h > 1 else 'Page'
    except Exception:
        pass
    if w > 1 and h > 1:
        v.X = w / 2.0
        v.Y = h / 2.0
    page.addView(v)
    doc.recompute()
    return v


def run():
    doc = App.ActiveDocument
    if doc is None:
        raise RuntimeError('open a part first')
    cam = _camera(Gui.ActiveDocument)
    if cam is None:
        raise RuntimeError('no 3D view open. Open the 3D model tab, turn it the way you want, then press New View.')
    d, r = cam
    srcs = _sources(doc)
    if not srcs:
        raise RuntimeError('no solid found. Select the part in the tree first.')
    page = _page(doc)
    doc.openTransaction('Lite New View')
    try:
        make(doc, srcs, page, d * -1, r)
    finally:
        doc.commitTransaction()
    try:
        page.ViewObject.doubleClicked()
    except Exception:
        pass
