# 3D Section (Lite): cut a linked copy of the 3D part with a plane, cut face in orange.
import FreeCAD as App
import FreeCADGui as Gui
import LiteCommon as LC

AMBER = (0.88, 0.54, 0.0)


def _solid_obj(sel):
    for s in sel:
        ob = s.Object
        if ob.TypeId == 'PartDesign::Body' or (hasattr(ob, 'Shape') and not ob.Shape.isNull() and ob.Shape.Solids):
            try:
                body = ob.getParentGeoFeatureGroup()
            except Exception:
                body = None
            if body is not None and body.TypeId == 'PartDesign::Body':
                return body
            return ob
    for ob in App.ActiveDocument.Objects:
        if ob.TypeId == 'PartDesign::Body' and ob.Shape.Solids:
            return ob
    return None


def _picked_plane(sel):
    for s in sel:
        for sub in s.SubObjects:
            if sub.ShapeType == 'Face':
                try:
                    srf = sub.Surface
                    if 'Plane' in srf.TypeId or srf.__class__.__name__ == 'Plane':
                        n = sub.normalAt(0, 0)
                        return sub.CenterOfMass, n
                except Exception:
                    pass
    return None


def make(obj, origin, normal, name='Section3D'):
    doc = obj.Document
    n = App.Vector(normal)
    n.normalize()
    u = n.cross(App.Vector(0, 0, 1))
    if u.Length < 1e-6:
        u = n.cross(App.Vector(1, 0, 0))
    u.normalize()
    v = n.cross(u)
    L = obj.Shape.BoundBox.DiagonalLength * 2 + 10
    rot = App.Rotation(App.Matrix(u.x, v.x, n.x, 0, u.y, v.y, n.y, 0, u.z, v.z, n.z, 0, 0, 0, 0, 1))
    box = doc.addObject('Part::Box', name + 'Tool')
    box.Length = L
    box.Width = L
    box.Height = L
    box.Placement = App.Placement(origin - u * (L / 2.0) - v * (L / 2.0), rot)
    cut = doc.addObject('Part::Cut', name)
    cut.Base = obj
    cut.Tool = box
    cut.Label = name
    doc.recompute()
    full = obj.Shape.Volume
    if cut.Shape.isNull() or cut.Shape.Volume < 1e-6 or abs(cut.Shape.Volume - full) < 1e-6 * max(full, 1):
        doc.removeObject(cut.Name)
        doc.removeObject(box.Name)
        raise RuntimeError('the plane does not cut the part. Change the offset.')
    if App.GuiUp:
        box.ViewObject.Visibility = False
        obj.ViewObject.Visibility = False
        cut.ViewObject.Visibility = True
        try:
            cols = []
            for f in cut.Shape.Faces:
                on = False
                try:
                    on = abs((f.CenterOfMass - origin).dot(n)) < 1e-4 and abs(abs(f.normalAt(0, 0).dot(n)) - 1) < 1e-4
                except Exception:
                    pass
                cols.append(AMBER if on else (0.75, 0.78, 0.82))
            cut.ViewObject.DiffuseColor = cols
        except Exception:
            pass
    return cut


def run():
    from PySide import QtGui
    doc = App.ActiveDocument
    if doc is None:
        raise RuntimeError('open a part first')
    sel = Gui.Selection.getSelectionEx()
    obj = _solid_obj(sel)
    if obj is None:
        raise RuntimeError('no solid found. Select the part (or a flat face on it).')
    picked = _picked_plane(sel)
    d = QtGui.QDialog(Gui.getMainWindow())
    d.setWindowTitle('3D Section')
    lay = QtGui.QFormLayout(d)
    lay.addRow(QtGui.QLabel('Part: %s' % obj.Label))
    pl = QtGui.QComboBox()
    items = ['Front (XZ, cut along Y)', 'Top (XY, cut along Z)', 'Side (YZ, cut along X)']
    if picked:
        items.insert(0, 'Picked face')
    items.insert(0, 'Draw lines on the 3D view (snaps)')
    pl.addItems(items)
    lay.addRow('Plane', pl)
    off = QtGui.QDoubleSpinBox()
    off.setRange(-100000, 100000)
    off.setDecimals(2)
    off.setSuffix(' mm')
    lay.addRow('Offset from centre (or face)', off)
    flip = QtGui.QCheckBox('Flip (remove the other half)')
    lay.addRow(flip)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    lay.addRow(bb)
    if not d.exec_():
        return
    t = pl.currentText()
    if t.startswith('Draw lines'):
        import LineSection3D
        LineSection3D.start(obj)
        return
    c = obj.Shape.BoundBox.Center
    if t == 'Picked face':
        o, n = picked
    elif t.startswith('Front'):
        o, n = c, App.Vector(0, -1, 0)
    elif t.startswith('Top'):
        o, n = c, App.Vector(0, 0, 1)
    else:
        o, n = c, App.Vector(1, 0, 0)
    if t == 'Picked face':
        n = n * -1
    o = o + n * (-off.value()) if t == 'Picked face' else o + n * off.value()
    if flip.isChecked():
        n = n * -1
    k = 1
    while doc.getObject('Section3D%03d' % k):
        k += 1
    doc.openTransaction('3D Section')
    try:
        make(obj, o, n, 'Section3D%03d' % k)
    finally:
        doc.commitTransaction()
    try:
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass
    LC.log('3D Section made on %s' % obj.Label)
