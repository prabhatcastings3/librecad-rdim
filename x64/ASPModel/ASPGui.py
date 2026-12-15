# -*- coding: utf-8 -*-
# ASP Model - windows, side panels, ribbon tabs, smart toolbar, command search, pie menu.
# The geometry is in ASPGeo / ASPCheck (tested headless); this file only asks and shows.
# Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui
import LiteCommon as LC
import ShapeMaker as SM
import ASPGeo as G
import ASPCheck as C

UserError = G.UserError
HERE = os.path.dirname(os.path.abspath(__file__))
WB = 'ASPModelWorkbench'
PREF = 'User parameter:BaseApp/Preferences/Mod/ASPModel'


def icon(name):
    return os.path.join(HERE, 'icons', name + '.svg')


def qicon(pix):
    """Icon of a command: a file path or a FreeCAD built-in icon name."""
    from PySide import QtGui, QtCore
    if not pix:
        return QtGui.QIcon()
    if os.path.isfile(pix):
        return QtGui.QIcon(pix)
    for p in (':/icons/%s.svg' % pix, ':/icons/%s.png' % pix, ':/icons/%s' % pix):
        if QtCore.QFile.exists(p):
            return QtGui.QIcon(p)
    try:
        ic = Gui.getIcon(pix)
        if ic is not None:
            return ic
    except Exception:
        pass
    return QtGui.QIcon()


def prefs():
    return App.ParamGet(PREF)


def guard(title, fn, *a):
    try:
        return fn(*a)
    except UserError as e:
        LC.info(title, str(e))
    except Exception as e:
        LC.fail(title, e)


# ---------------------------------------------------------------- r28: one task panel at a time
SKETCH_TOOLS = ('ASP_SnapEdges', 'ASP_TypedPoint', 'ASP_CloseSketch', 'Std_Undo', 'Std_Redo')
NO_CLOSE = ('ASP_HelpStrip', 'ASP_SimpleMode', 'ASP_Theme', 'ASP_CommandSearch', 'ASP_ModelGuide', 'ASP_PieSettings', 'Std_Save',
            'Std_SaveAs', 'ASP_DrawingHelper')
REJECT_WORDS = ('Measur', 'Select feature', 'Select a plane', 'Allow used features')


def _simple():
    try:
        import ASPSimple
        return ASPSimple.simple_on()
    except Exception:
        return False


def _pump(n=4):
    from PySide import QtGui
    for i in range(n):
        QtGui.QApplication.processEvents()


def _task_view():
    from PySide import QtGui
    mw = LC.mw()
    for w in mw.findChildren(QtGui.QWidget) if mw else ():
        if w.metaObject().className().endswith('TaskView::TaskView'):
            return w
    return None


def _press_task_button(accept=True):
    """Press OK (or Close / Cancel) on the panel in Combo View > Tasks, like the user would."""
    from PySide import QtGui
    tv = _task_view()
    if tv is None:
        return False
    txt = ' '.join([x.text() for x in tv.findChildren(QtGui.QLabel)] + [x.title() for x in tv.findChildren(QtGui.QGroupBox)]
                   + [x.windowTitle() for x in tv.findChildren(QtGui.QWidget)])
    if any(k in txt for k in REJECT_WORDS):
        accept = False      # Measure / plane picker: just close, accepting would add things
    B = QtGui.QDialogButtonBox
    order = (B.Ok, B.Apply, B.Close, B.Cancel) if accept else (B.Close, B.Cancel)
    for bb in tv.findChildren(B):
        for r in order:
            b = bb.button(r)
            if b is not None and b.isVisible() and b.isEnabled() and not (accept and r == B.Apply):
                b.click()
                return True
    return False


def finish_task(cmd=''):
    """Before a tool runs: a panel that is still open (sketch, Pad, Fillet, Measure ...) is finished (OK),
    so the tool runs on the first press and nothing done before is undone. Returns True if one was closed."""
    try:
        cmd = cmd or ''
        if cmd in NO_CLOSE or cmd.startswith('Std_View'):
            return False
        try:
            import ASPSimple
            ASPSimple._W['fn'] = None      # r29: another tool stops a 'click a face' wait
        except Exception:
            pass
        gd = Gui.ActiveDocument
        sk = _editing_sketch()
        if sk is not None and (cmd.startswith('Sketcher_') or cmd in SKETCH_TOOLS):
            return False
        busy = Gui.Control.activeDialog() or (gd is not None and gd.getInEdit() is not None)
        if not busy:
            return False
        try:
            import ASPSimple
            ASPSimple.cancel_pending_draw(sk)   # another tool closes a Draw on Face sketch: no Pull/Push popup
        except Exception:
            pass
        if sk is not None:
            gd.resetEdit()
            sk.Document.recompute()
        elif Gui.Control.activeDialog():
            _press_task_button(True)
        _pump()
        if Gui.Control.activeDialog():
            Gui.Control.closeDialog()       # could not be accepted: closed, its work is kept (not undone)
            _pump()
        if gd is not None and gd.getInEdit() is not None:
            gd.resetEdit()
        try:
            if App.getActiveTransaction():
                App.closeActiveTransaction()    # commit: an X later never takes earlier steps away
        except Exception:
            pass
        if App.ActiveDocument is not None:
            App.ActiveDocument.recompute()
        LC.log('finish_task: open panel finished before %s' % cmd)
        return True
    except Exception as e:
        LC.log('finish_task: %s' % e)
        return False


def _doc():
    d = App.ActiveDocument
    if d is None:
        d = App.newDocument('Part')
    return d


def _sel():
    return SM._sel()


def _first(kind):
    """First selected (object, [subs]) with a face / edge / solid / anything."""
    for o, s in _sel():
        if kind == 'face' and any(x.startswith('Face') for x in s):
            return [(o, [x for x in s if x.startswith('Face')][:1])]
        if kind == 'edge' and (any(x.startswith('Edge') for x in s) or (hasattr(o, 'Shape') and o.Shape.Edges and not o.Shape.Solids)):
            return [(o, [x for x in s if x.startswith('Edge')][:1])]
        if kind == 'solid' and SM._is_solid(o):
            return [(o, [])]
        if kind == 'any':
            return [(o, [])]
    return []


def _body_now(doc, made=None):
    """Active body, else the body of the selection, else wrap a selected solid."""
    b = G.active_body(doc)
    if b is not None and b.Tip is not None:
        return b
    for o, s in _sel():
        bb = G.body_of(o)
        if bb is not None:
            return bb
        if SM._is_solid(o):
            return G.auto_body(doc, o, made)
    bodies = [o for o in doc.Objects if o.TypeId == 'PartDesign::Body' and o.Tip is not None]
    if len(bodies) == 1:
        return bodies[0]
    raise UserError('Click the part first (or make its Body active).')


class Form(SM._Form):
    """Shape Maker form (picks, numbers, presets, live preview) that knows how to take
    Body features out again on preview / cancel."""

    def clear(self):
        for o in reversed(self.made):
            try:
                if o.Document is None:
                    continue
            except Exception:
                continue
            try:
                if o.TypeId != 'PartDesign::Body' and G.body_of(o) is not None and o in G.body_of(o).Group:
                    G.remove_feature(o)
                else:
                    SM.drop(self.doc, o)
            except Exception:
                pass
        self.made = []
        for o in self.hidden:
            SM.show(o)
        self.hidden = []
        self.doc.recompute()

    def accept(self):
        SM._Form.accept(self)
        if self.done and 'face' in self.picks and self.made:     # r29: Repeat Last does this cut again
            v = dict(self.vals())
            v.pop('face', None)
            _LAST.update(title=self.d.windowTitle(), build=self.build, vals=v)


_LAST = {}


def run_repeat():
    """r29: the last face cut (same sizes) on the face clicked now."""
    if not _LAST:
        raise UserError('Make a cut first (Slot / Pocket, Holes, End Cut, Push / Pull), then click a new face and press Repeat Last.')
    sel = _first('face')
    if not sel:
        import ASPSimple
        ASPSimple.wait_for_face('Repeat Last', run_repeat)
        return None
    doc = App.ActiveDocument
    v = dict(_LAST['vals'])
    v['face'] = sel
    made = []
    doc.openTransaction('Repeat ' + _LAST['title'])
    try:
        f, rep = _LAST['build'](v, made)
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()
    doc.recompute()
    try:
        Gui.Selection.clearSelection()
        import ASPSimple
        ASPSimple.show_help('Repeat Last', '%s again: %s. Click another face and press Repeat Last.'
                            % (_LAST['title'], ' | '.join(rep)), force=True)
    except Exception:
        pass
    return f


def _face_target(v, key, made, what='face'):
    picks = v[key]
    if not picks or not picks[0][1]:
        raise UserError('Press Pick next to %s and click it on the part.' % what)
    o, subs = picks[0]
    return G.target(App.ActiveDocument, o, subs, made)


def _form(title, intro, fields, build, optional=()):
    f = Form(title, intro, fields, build, tool='ASP ' + title)
    f.optional = tuple(optional)
    f.run()
    return f


MM = (0, 100000, 1, ' mm')
MMs = (-100000, 100000, 1, ' mm')
DEG = (0, 89, 1, ' deg')


# ================================================================ Shape tab
def run_block(kind='Block'):
    d = _doc()
    fields = [('Kind', 'Shape', 'choice', kind, ('Block', 'Cylinder', 'Tube', 'Cone', 'Plate with corner radius')),
              ('Length', 'Length X (diameter for round)', 'num', 100.0, MM),
              ('Width', 'Width Y (inner / top diameter)', 'num', 60.0, MM),
              ('Height', 'Height Z', 'num', 40.0, MM),
              ('CornerRadius', 'Plate corner radius', 'num', 5.0, MM)]

    def build(v, made):
        o = G.basic_shape(d, v['Kind'], made, Length=v['Length'], Width=v['Width'], Height=v['Height'],
                          CornerRadius=v['CornerRadius'])
        return o, ['%s ready, in a Body. Sketch or cut on its faces now.' % v['Kind']]
    _form('Basic Shape', 'Type the sizes. The shape goes into a Body by itself, ready for cuts and holes.', fields, build)


def run_cylinder():
    run_block('Cylinder')


# ================================================================ Sketch tab
def run_sketch_on_face():
    doc = _doc()
    sel = _first('face')
    if not sel:
        # no face clicked: FreeCAD's own new sketch (pick a plane)
        if 'PartDesign_NewSketch' in Gui.listCommands():
            Gui.runCommand('PartDesign_NewSketch')
            return
        raise UserError('Click a flat face on the part, then press Sketch on Face.')
    o, subs = sel[0]
    sk, body = G.new_sketch_on_face(doc, o, subs[0])
    keep_sketch_here(doc)
    Gui.ActiveDocument.setEdit(sk.Name)
    if prefs().GetBool('AutoSnapEdges', True):
        try:
            G.project_face_edges(sk, sk.AttachmentSupport[0][0], sk.AttachmentSupport[0][1][0])
        except Exception as e:
            LC.log('snap edges: %s' % e)
    easy_sketch_panel()


def keep_sketch_here(doc=None):
    """Sketches open for editing inside ASP Model (FreeCAD would switch to the Sketcher workbench)."""
    doc = doc or App.ActiveDocument
    if doc is None:
        return
    for o in doc.Objects:
        if o.TypeId != 'Sketcher::SketchObject':
            continue
        try:
            vo = o.ViewObject
            if 'EditingWorkbench' in vo.PropertiesList and vo.EditingWorkbench in ('', 'SketcherWorkbench', 'PartDesignWorkbench'):
                vo.EditingWorkbench = WB
        except Exception:
            pass


def _editing_sketch():
    try:
        vp = Gui.ActiveDocument.getInEdit()
        o = vp.Object if vp is not None else None
        if o is not None and o.TypeId == 'Sketcher::SketchObject':
            return o
    except Exception:
        pass
    return None


def run_snap_edges():
    sk = _editing_sketch()
    if sk is None:
        sel = _first('face')
        if sel:
            run_sketch_on_face()
            return
        raise UserError('Open a sketch on a face first (Sketch on Face), then press Snap to Edges.')
    sup = getattr(sk, 'AttachmentSupport', None) or getattr(sk, 'Support', None)
    if not sup:
        raise UserError('This sketch is not on a face, so there are no edges to snap to.')
    n = G.project_face_edges(sk, sup[0][0], sup[0][1][0])
    LC.mw().statusBar().showMessage('Snap to Edges: %d edges of the face added (yellow). Click on them while drawing.' % n, 8000)


def run_close_sketch():
    sk = _editing_sketch()
    if sk is None:
        sel = [o for o, s in _sel() if o.TypeId == 'Sketcher::SketchObject']
        sk = sel[0] if sel else None
    if sk is None:
        raise UserError('Open or select the sketch first.')
    a = G.auto_close(sk, prefs().GetFloat('CloseGap', 1.0))
    b = G.constrain_to_edges(sk, prefs().GetFloat('CloseGap', 1.0))
    left = len(G.open_ends(sk))
    LC.info('Close & Fix Sketch', '%d gap(s) closed, %d point(s) fixed to the face edges.%s'
            % (a, b, ' Still %d open end(s) - look for the red points.' % left if left else ' The sketch is closed.'))


_EASY = {}


def easy_sketch_panel():
    """Side panel while sketching: Snap to Edges, typed points (x,y  @dx,dy  L<A), close & fix."""
    from PySide import QtGui, QtCore
    mw = LC.mw()
    dw = _EASY.get('dock')
    if dw is not None:
        dw.show()
        dw.raise_()
        return dw
    dw = QtGui.QDockWidget('Easy Sketch', mw)
    dw.setObjectName('ASPEasySketch')
    w = QtGui.QWidget()
    lay = QtGui.QVBoxLayout(w)
    big = QtGui.QPushButton(QtGui.QIcon(icon('snapedges')), '  Snap to Edges')
    big.setMinimumHeight(44)
    big.setIconSize(QtCore.QSize(28, 28))
    big.setToolTip('Every edge of the face becomes yellow help lines: lines you draw snap to them')
    big.clicked.connect(lambda: guard('Snap to Edges', run_snap_edges))
    lay.addWidget(big)
    lay.addWidget(QtGui.QLabel('Type and press Enter (mm):\n  x,y   (from the sketch origin)\n  @dx,dy  (from the last point)\n'
                               '  50<17  (length 50 at 17 deg)\n  50  (50 on, same direction)\n'
                               '  R20<90  (arc radius 20, turn 90 left; -90 right)'))
    ed = QtGui.QLineEdit()
    ed.setPlaceholderText('e.g. 0,0 then 120,0 then @0,40 then 50<17')
    lay.addWidget(ed)
    arow = QtGui.QHBoxLayout()      # r29: arc by radius and angle, no dragging
    ar = QtGui.QDoubleSpinBox()
    ar.setRange(0.01, 100000)
    ar.setValue(20)
    ar.setSuffix(' mm')
    ar.setObjectName('ASPArcRadius')
    aa = QtGui.QDoubleSpinBox()
    aa.setRange(-359, 359)
    aa.setValue(90)
    aa.setSuffix(' deg')
    aa.setObjectName('ASPArcAngle')
    barc = QtGui.QPushButton('Add arc')
    arow.addWidget(QtGui.QLabel('Arc R'))
    arow.addWidget(ar)
    arow.addWidget(aa)
    arow.addWidget(barc)
    lay.addLayout(arow)
    st = QtGui.QLabel('Start: type the first point.')
    st.setWordWrap(True)
    lay.addWidget(st)
    row = QtGui.QHBoxLayout()
    bnew = QtGui.QPushButton('New line start')
    bclose = QtGui.QPushButton('Close shape')
    row.addWidget(bnew)
    row.addWidget(bclose)
    lay.addLayout(row)
    fix = QtGui.QPushButton(QtGui.QIcon(icon('closesketch')), '  Close gaps + fix to face edges')
    fix.setMinimumHeight(36)
    fix.clicked.connect(lambda: guard('Close & Fix', run_close_sketch))
    lay.addWidget(fix)
    leave = QtGui.QPushButton('Done (leave sketch)')
    leave.clicked.connect(lambda: Gui.runCommand('Sketcher_LeaveSketch') if 'Sketcher_LeaveSketch' in Gui.listCommands()
                          else Gui.ActiveDocument.resetEdit())
    lay.addWidget(leave)
    lay.addStretch(1)
    dw.setWidget(w)
    mw.addDockWidget(_right(), dw)
    state = {'pts': [], 'first': None, 'dir': (1.0, 0.0), 'prev': None}

    def arc(R, A):
        sk = _editing_sketch()
        if sk is None or not state['pts']:
            st.setText('Type the first point, then the arc.')
            return
        gid, epos, end, nd = G.add_arc(sk, state['pts'][-1], state['dir'], R, A, state['prev'])
        state.update(dir=nd, prev=(gid, epos))
        state['pts'].append(end)
        sk.Document.recompute()
        st.setText('Arc R%g, %g deg to %.3f, %.3f. Next point, or Close shape.' % (R, A, end[0], end[1]))

    def enter():
        sk = _editing_sketch()
        if sk is None:
            st.setText('Open a sketch first (Sketch on Face).')
            return
        last = state['pts'][-1] if state['pts'] else (0.0, 0.0)
        try:
            step = G.parse_step(ed.text(), last, state['dir'])
        except UserError as e:
            st.setText(str(e))
            return
        ed.clear()
        if step[0] == 'arc':
            arc(step[1], step[2])
            return
        p = step[1]
        if not state['pts']:
            state['pts'] = [p]
            state['first'] = p
            st.setText('Start at %.3f, %.3f. Type the next point.' % p)
        else:
            q = state['pts'][-1]
            if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < 1e-12:
                return
            ids = G.add_polyline(sk, [q, p])
            if state['prev'] is not None and ids:
                try:
                    import Sketcher
                    sk.addConstraint(Sketcher.Constraint('Coincident', state['prev'][0], state['prev'][1], ids[0], 1))
                except Exception:
                    pass
            state['dir'] = (p[0] - q[0], p[1] - q[1])
            state['prev'] = (ids[-1], 2) if ids else state['prev']
            state['pts'].append(p)
            sk.Document.recompute()
            st.setText('Line to %.3f, %.3f. Next point, or Close shape.' % p)

    def new_start():
        state.update(pts=[], dir=(1.0, 0.0), prev=None)
        st.setText('Start: type the first point.')

    def close_shape():
        sk = _editing_sketch()
        if sk is None or len(state['pts']) < 3:
            st.setText('Type at least 3 points first.')
            return
        G.add_polyline(sk, [state['pts'][-1], state['first']])
        _join_last(sk)
        G.auto_close(sk, 1e-3)
        sk.Document.recompute()
        state.update(pts=[], dir=(1.0, 0.0), prev=None)
        st.setText('Shape closed. Type a new first point for another shape.')
    ed.returnPressed.connect(enter)
    bnew.clicked.connect(new_start)
    bclose.clicked.connect(close_shape)
    barc.clicked.connect(lambda: arc(ar.value(), aa.value()))
    _EASY['dock'] = dw
    dw.show()
    return dw


def _join_last(sk):
    """The new line starts where the previous one ended: coincident."""
    import Sketcher
    n = len(sk.Geometry)
    if n < 2:
        return
    a, b = sk.Geometry[n - 2], sk.Geometry[n - 1]
    try:
        if (App.Vector(a.EndPoint) - App.Vector(b.StartPoint)).Length < 1e-6:
            sk.addConstraint(Sketcher.Constraint('Coincident', n - 2, 2, n - 1, 1))
    except Exception:
        pass


def run_typed_point():
    easy_sketch_panel()


# ================================================================ Cut tab
def run_endcut():
    _doc()
    fields = [('face', 'End face', 'pick', _first('face'), 'face'),
              ('Mode', 'Type', 'choice', 'Angle', ('Angle', 'Inset at top')),
              ('Angle', 'Angle from vertical', 'num', 17.0, DEG),
              ('Inset', 'Or: inset at the top', 'num', 26.416, (0, 100000, 0.1, ' mm')),
              ('Hinge', 'Cut starts at', 'choice', 'Bottom edge', ('Bottom edge', 'Top edge'))]

    def build(v, made):
        b, tip, subs = _face_target(v, 'face', made, 'End face')
        if v['Mode'] == 'Inset at top':
            f = G.end_cut(b, subs[0], None, v['Inset'], v['Hinge'], made)
        else:
            f = G.end_cut(b, subs[0], v['Angle'], None, v['Hinge'], made)
        return f, [C.describe(f)]
    _form('End Cut', 'Click the end face. Type the angle from vertical (e.g. 17) or how far it goes in at the top '
          '(e.g. 26.416). No sketch needed.', fields, build)


def run_slot():
    _doc()
    fields = [('face', 'Face', 'pick', _first('face'), 'face'),
              ('Kind', 'Kind', 'choice', 'Pocket', G.SLOT_KINDS),
              ('Length', 'Length (0 = right across, step)', 'num', 60.0, MM),
              ('Width', 'Width', 'num', 20.0, MM),
              ('Depth', 'Depth', 'num', 10.0, MM),
              ('Through', 'Through all', 'check', False, None),
              ('X', 'Centre X', 'num', 0.0, MMs), ('Y', 'Centre Y', 'num', 0.0, MMs),
              ('PosFrom', 'X / Y from', 'choice', 'Face centre', G.POS_FROM),
              ('Rotation', 'Turn on the face', 'num', 0.0, (-360, 360, 5, ' deg')),
              ('CornerRadius', 'Pocket corner radius', 'num', 0.0, MM),
              ('Slant', 'Pocket wall slant (0 = straight walls)', 'num', 0.0, (0, 79, 1, ' deg')),
              ('StepSide', 'Step on which edge', 'choice', 'Right', G.STEP_SIDES)]

    def build(v, made):
        b, tip, subs = _face_target(v, 'face', made)
        vals = dict((k, v[k]) for k in ('Length', 'Width', 'Depth', 'Through', 'X', 'Y', 'PosFrom', 'Rotation',
                                         'CornerRadius', 'StepSide', 'Slant'))
        f = G.slot(b, subs[0], v['Kind'], made, **vals)
        return f, [C.describe(f)]
    _form('Slot / Step / Pocket', 'Click the face, type the sizes and where. X runs along the part X '
          '(or Y on end faces), Y goes up / along Y.', fields, build)


GROOVE_CHOICES = ('Square', 'Round (arc bottom)', 'V', 'U (round bottom)', 'Dovetail')


def run_groove(path=None):
    _doc()
    sel = [(path, [])] if path is not None else _first('edge')
    fields = [('edge', 'Drawing on the face, a line or an edge', 'pick', sel, 'edge'),
              ('Profile', 'Groove shape', 'choice', 'Square', GROOVE_CHOICES),
              ('Width', 'Width (Square, U, Dovetail)', 'num', 10.0, MM),
              ('Depth', 'Depth', 'num', 5.0, MM),
              ('Radius', 'Arc radius (Round)', 'num', 5.0, MM),
              ('VAngle', 'V angle (V)', 'num', 90.0, (1, 179, 5, ' deg')),
              ('Angle', 'Dovetail angle', 'num', 15.0, DEG),
              ('ExtendEnds', 'Run out past both ends (straight)', 'check', path is None, None),
              ('OtherFace', 'Cut into the other face', 'check', False, None)]

    def build(v, made):
        if not v['edge']:
            raise UserError('Press Pick and click an edge of the part, or a line / sketch to follow.')
        o, subs = v['edge'][0]
        vals = dict((k, v[k]) for k in ('Profile', 'Width', 'Depth', 'Radius', 'VAngle', 'Angle', 'ExtendEnds', 'OtherFace'))
        if SM._is_solid(o) and subs:
            b, tip, s2 = G.target(App.ActiveDocument, o, subs, made)
            f = G.groove(b, edge=s2[0], made=made, **vals)
        else:
            b = G.body_of(o) or _body_now(App.ActiveDocument, made)
            f = G.groove(b, path=(o, subs), made=made, **vals)
        return f, [C.describe(f)]
    return _form('Groove', 'Pick the drawing (or a line / edge) and the groove shape. The cut runs along the whole drawing. '
                 'Square: width + depth. Round: arc radius + depth (up to the radius). V: angle + depth.', fields, build)


def run_pushpull():
    _doc()
    fields = [('face', 'Face', 'pick', _first('face'), 'face'),
              ('Distance', 'Distance (+ out, - in)', 'num', 5.0, MMs)]

    def build(v, made):
        b, tip, subs = _face_target(v, 'face', made)
        f = G.push_pull(b, subs[0], v['Distance'], made)
        return f, [C.describe(f)]
    f = _form('Push / Pull', 'Click a face. Type how far: plus pulls it out (adds), minus pushes it in (removes). '
              'Use the arrows or the mouse wheel on the number to drag it live.', fields, build)
    try:
        f.w['Distance'].setKeyboardTracking(True)
    except Exception:
        pass


# ================================================================ Holes tab
def run_holes():
    _doc()
    fields = [('face', 'Face', 'pick', _first('face'), 'face'),
              ('HoleType', 'Type', 'choice', 'Drilled', G.HOLE_TYPES),
              ('Diameter', 'Drill diameter', 'num', 10.0, (0.1, 10000, 0.5, ' mm')),
              ('Thread', 'Thread (tapped / helicoil)', 'text', 'M12', 'M12, 1/2-13 UNC, 1.25-7 UNC'),
              ('HeliSize', 'Heli-Coil size (fills the core)', 'choice', G.HELICOIL_NONE, G.HELICOIL_NAMES),
              ('Depth', 'Depth', 'num', 20.0, MM),
              ('Through', 'Through all', 'check', False, None),
              ('CBoreDia', 'Counterbore / spotface dia', 'num', 18.0, MM),
              ('CBoreDepth', 'Counterbore depth', 'num', 10.0, MM),
              ('Positions', 'Typed X,Y list (or empty)', 'text', '', '38.1,50; -38.1,50'),
              ('CountX', 'Grid holes along X', 'num', 1, (1, 500, 1, '')),
              ('CountY', 'Grid holes along Y', 'num', 1, (1, 500, 1, '')),
              ('PitchX', 'Grid spacing X', 'num', 38.1, MM),
              ('PitchY', 'Grid spacing Y', 'num', 101.6, MM),
              ('X', 'Hole / grid centre X', 'num', 0.0, MMs),
              ('Y', 'Hole / grid centre Y', 'num', 0.0, MMs),
              ('PosFrom', 'X / Y from', 'choice', 'Face centre', G.POS_FROM)]

    def build(v, made):
        b, tip, subs = _face_target(v, 'face', made)
        vals = dict((k, v[k]) for k, l, kk, d, e in fields if k not in ('face', 'HeliSize'))
        row = G.helicoil_row(v['HeliSize'])
        if row is not None:
            vals['Thread'] = row[1]
            vals['HoleType'] = 'Helicoil core'
        vals['CountX'] = int(round(vals['CountX']))
        vals['CountY'] = int(round(vals['CountY']))
        f = G.holes(b, subs[0], made, **vals)
        msg = [C.describe(f)]
        if v['HoleType'] in ('Tapped', 'Helicoil core'):
            th = G.parse_thread(v['Thread'])
            msg.append('tap drill %.2f, helicoil core %g%s (check the insert maker chart)'
                       % (th['tap'], th['helicoil'], (' - ' + th['helicoil_note']) if th.get('helicoil_note') else ''))
        return f, msg
    f = _form('Holes & Bolt Pattern', 'Click the face. One hole: type X, Y. A pattern: grid count and spacing '
          '(e.g. 2 x 2 at 38.1 x 101.6), or a typed X,Y list.', fields, build)

    def heli(i):
        row = G.helicoil_row(f.w['HeliSize'].currentText())
        if row is None:
            return
        f.w['Thread'].setText(row[1])
        f.w['HoleType'].setCurrentIndex(list(G.HOLE_TYPES).index('Helicoil core'))
        f.w['Diameter'].setValue(row[2])
    try:
        f.w['HeliSize'].currentIndexChanged.connect(heli)
    except Exception:
        pass
    return f


# ================================================================ r27 Simple Mode / help strip / Draw on Face
def run_draw_on_face():
    import ASPSimple
    ASPSimple.draw_on_face()


def run_simple_mode():
    import ASPSimple
    ASPSimple.toggle_simple()


def run_help_strip():
    import ASPSimple
    ASPSimple.toggle_help()


def run_library():
    _doc()
    names = sorted(C.library())
    fields = [('face', 'Face', 'pick', _first('face'), 'face'),
              ('item', 'Feature', 'choice', names[0], names),
              ('X', 'Centre X', 'num', 0.0, MMs), ('Y', 'Centre Y', 'num', 0.0, MMs)]

    def build(v, made):
        b, tip, subs = _face_target(v, 'face', made)
        f = C.place_from_library(v['item'], b, subs[0], made, v['X'], v['Y'])
        return f, [C.describe(f)]
    _form('Feature Library', 'Pick a saved feature and click the face to put it on. Save your own with '
          '"Save to Library" (select one of your holes / slots / pads first).', fields, build)


def run_library_save():
    from PySide import QtGui
    sel = [o for o, s in _sel() if hasattr(getattr(o, 'Proxy', None), 'PROPS')]
    if not sel:
        raise UserError('Select one of your ASP holes, slots, pads, end cuts or push/pulls first.')
    name, ok = QtGui.QInputDialog.getText(LC.mw(), 'Save to Library', 'Name (e.g. Helicoil 1.25-7 x 50 deep):')
    if ok:
        n = C.save_to_library(name, sel[0])
        LC.info('Save to Library', '"%s" saved. It is in Feature Library now.' % n)


# ================================================================ Finish tab
def run_chamferall():
    return run_radiusall('Chamfer')


def run_radiusall(finish='Round'):
    doc = _doc()
    cham = finish == 'Chamfer'
    fields = [('Radius', 'Chamfer size (45 deg)' if cham else 'Radius', 'num', 1.0 if cham else 3.0, (0.1, 1000, 0.5, ' mm')),
              ('skip', 'Edges to keep sharp (optional)', 'pick', [], 'edges')]

    def build(v, made):
        b = _body_now(doc, made)
        skip = []
        if v['skip']:
            o, subs = v['skip'][0]
            b2, tip, skip = G.target(doc, o, subs, made)
            b = b2
        f = G.radius_all(b, v['Radius'], skip, made, finish)
        return f, [C.describe(f)]
    f = _form('Chamfer All Edges' if cham else 'Radius All Edges',
              ('One 45 deg chamfer' if cham else 'One radius') + ' on every edge of the part. Pick edges to keep sharp '
              '(machined faces). Or press a ready size.', fields, build, ('skip',))
    ready_buttons(f.d, [s for k, s in G.READY_SIZES if k == finish], cham,
                  lambda x: (f.w['Radius'].setValue(x), f.accept()))
    return f


def ready_buttons(d, sizes, cham, fn):
    """r29: one-click ready sizes (0.5 / 1 / 2 x 45 deg, R1 / R2 / R5) above the OK button."""
    from PySide import QtGui
    row = QtGui.QHBoxLayout()
    row.addWidget(QtGui.QLabel('Ready:'))
    for x in sizes:
        b = QtGui.QPushButton(('%g x 45\u00b0' % x) if cham else ('R%g' % x))
        b.setObjectName('ASPReady')
        b.setMinimumHeight(30)
        b.clicked.connect(lambda checked=False, x=x: fn(x))
        row.addWidget(b)
    lay = d.layout()
    lay.insertLayout(max(0, lay.count() - 1), row)
    return row


def size_box(o):
    """r29: double-click a round / chamfer: only its size in mm."""
    from PySide import QtGui
    kind, cur, prop = G.finish_size(o)
    d = QtGui.QDialog(LC.mw())
    d.setObjectName('ASPSizeBox')
    d.setWindowTitle('%s size' % kind)
    d.setModal(False)
    lay = QtGui.QVBoxLayout(d)
    row = QtGui.QHBoxLayout()
    row.addWidget(QtGui.QLabel('Chamfer size (45 deg)' if kind == 'Chamfer' else 'Radius'))
    sp = QtGui.QDoubleSpinBox()
    sp.setRange(0.01, 10000)
    sp.setDecimals(2)
    sp.setSuffix(' mm')
    sp.setValue(cur)
    row.addWidget(sp, 1)
    lay.addLayout(row)
    st = QtGui.QLabel(o.Label)
    st.setWordWrap(True)
    lay.addWidget(st)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    lay.addWidget(bb)

    def ok(*a):
        try:
            LC.undo_step(o.Document, '%s size' % kind, G.set_finish_size, o, sp.value())    # r30: Undo works
        except UserError as e:
            st.setStyleSheet('color:#c62828;font-weight:bold')
            st.setText(str(e))
            return
        d.close()
    ready_buttons(d, [s for k, s in G.READY_SIZES if k == kind], kind == 'Chamfer', lambda x: (sp.setValue(x), ok()))
    bb.accepted.connect(ok)
    bb.rejected.connect(d.close)
    d.show()
    sp.setFocus()
    sp.selectAll()
    _KEEP.append(d)
    return d


def run_theme():
    """r29: Theme from the help strip / ASP Model menu (FreeCAD menu rebuilds can not remove it)."""
    from PySide import QtGui
    import LiteUIGui
    m = QtGui.QMenu(LC.mw())
    cur = App.ParamGet('User parameter:BaseApp/Preferences/Mod/Lite').GetString('Theme', 'Graphite')
    for key, text in (('Graphite', 'Lite Graphite'), ('FreeCAD', 'FreeCAD Default')):
        a = m.addAction(text)
        a.setCheckable(True)
        a.setChecked(key == cur)
        a.triggered.connect(lambda checked=False, key=key: LiteUIGui.switch_theme(key))
    _KEEP.append(m)
    m.popup(QtGui.QCursor.pos())
    return m


def run_castdraft():
    doc = _doc()
    fields = [('Angle', 'Draft angle', 'num', 2.0, (0.1, 30, 0.5, ' deg')),
              ('base', 'Parting face (optional, else bottom)', 'pick', [], 'face')]

    def build(v, made):
        if v['base']:
            b, tip, subs = _face_target(v, 'base', made)
            f = G.casting_draft(b, v['Angle'], None, subs[0], made)
        else:
            f = G.casting_draft(_body_now(doc, made), v['Angle'], None, None, made)
        return f, ['Draft %g deg on the side faces' % v['Angle']]
    _form('Draft for Casting', 'Tapers every side face so the pattern comes out of the sand. Pull direction is up (Z).',
          fields, build, ('base',))


def run_shell():
    doc = _doc()
    fields = [('faces', 'Faces to open (optional)', 'pick', [(o, s) for o, s in _first('face')], 'faces'),
              ('Thickness', 'Wall thickness', 'num', 5.0, (0.1, 1000, 0.5, ' mm'))]

    def build(v, made):
        if v['faces']:
            o, subs = v['faces'][0]
            b, tip, subs = G.target(doc, o, subs, made)
        else:
            b, subs = _body_now(doc, made), []
        f = G.shell(b, v['Thickness'], subs, made)
        return f, ['Shell %g mm, %d face(s) open' % (v['Thickness'], len(subs))]
    _form('Shell', 'Hollows the part, walls inside so the outside size stays. Pick faces to leave open.',
          fields, build, ('faces',))


def run_rib():
    doc = _doc()
    fields = [('line', 'Rib line (sketch line / edge)', 'pick', _first('edge'), 'edge'),
              ('Thickness', 'Rib thickness', 'num', 8.0, (0.1, 1000, 0.5, ' mm')),
              ('Plane', 'Plane', 'choice', 'Auto', ('Auto', 'YZ', 'XZ', 'XY')),
              ('Flip', 'Grow to the other side', 'check', False, None)]

    def build(v, made):
        if not v['line']:
            raise UserError('Pick the rib line.')
        o, subs = v['line'][0]
        b = _body_now(doc, made)
        f = G.rib(b, (o, subs), v['Thickness'], made, Plane=v['Plane'], Flip=v['Flip'])
        return f, [C.describe(f)]
    _form('Rib', 'Draw a line where the rib edge goes (e.g. a corner diagonal), pick it, type the thickness.',
          fields, build)


def run_mirrorhalf():
    doc = _doc()
    fields = [('Plane', 'Mirror about', 'choice', 'YZ plane (X=0)', G.MIRROR_PLANES),
              ('face', 'Face (for Picked face)', 'pick', [], 'face'),
              ('Offset', 'Move the plane', 'num', 0.0, MMs)]

    def build(v, made):
        if v['Plane'] == 'Picked face':
            b, tip, subs = _face_target(v, 'face', made)
            f = G.mirror_half(b, 'Picked face', subs[0], made, Offset=v['Offset'])
        else:
            f = G.mirror_half(_body_now(doc, made), v['Plane'], None, made, Offset=v['Offset'])
        return f, [C.describe(f)]
    _form('Mirror Half', 'Model one half, mirror it to make the whole part.', fields, build, ('face',))


def run_combine():
    doc = _doc()
    sel = [(o, []) for o, s in _sel()]
    fields = [('main', 'Main body', 'pick', sel[:1], 'object'),
              ('tool', 'Other body / part', 'pick', sel[1:2], 'object'),
              ('Mode', 'What to do', 'choice', 'Add', G.COMBINE)]

    def build(v, made):
        if not v['main'] or not v['tool']:
            raise UserError('Pick the main body and the other body.')
        m, t = v['main'][0][0], v['tool'][0][0]
        b, tip, s = G.target(doc, m, [], made)
        tb = G.body_of(t) or t
        f = G.combine(b, tb, v['Mode'], made)
        return f, [C.describe(f)]
    _form('Combine / Subtract / Intersect', 'Joins two bodies, cuts one from the other, or keeps the common part. '
          'The result stays editable in the main body.', fields, build)


def run_pattern():
    doc = _doc()
    feats = [(o, []) for o, s in _sel() if G.body_of(o) is not None and o.TypeId != 'PartDesign::Body']
    fields = [('feat', 'Feature to repeat', 'pick', feats[:1], 'object'),
              ('Mode', 'Pattern', 'choice', 'Linear', G.PATTERN_MODES),
              ('Count', 'How many', 'num', 3, (1, 1000, 1, '')),
              ('Spacing', 'Spacing', 'num', 30.0, MM),
              ('Direction', 'Direction / axis', 'choice', 'X', G.AXES),
              ('Count2', 'Grid rows', 'num', 2, (1, 1000, 1, '')),
              ('Spacing2', 'Row spacing', 'num', 30.0, MM),
              ('Direction2', 'Row direction', 'choice', 'Y', G.AXES),
              ('TotalAngle', 'Polar total angle', 'num', 360.0, (1, 360, 15, ' deg')),
              ('cx', 'Polar centre X', 'num', 0.0, MMs), ('cy', 'Polar centre Y', 'num', 0.0, MMs),
              ('curve', 'Curve (along curve)', 'pick', [], 'edge'),
              ('Reverse', 'Other way', 'check', False, None)]

    def build(v, made):
        if not v['feat']:
            raise UserError('Pick the feature (hole, slot, pad ...) in the tree or on the part.')
        o = v['feat'][0][0]
        b = G.body_of(o)
        if b is None:
            raise UserError('Pick a feature inside a Body.')
        vals = dict(Count=int(v['Count']), Spacing=v['Spacing'], Direction=v['Direction'], Count2=int(v['Count2']),
                    Spacing2=v['Spacing2'], Direction2=v['Direction2'], TotalAngle=v['TotalAngle'],
                    Centre=App.Vector(v['cx'], v['cy'], 0), Reverse=v['Reverse'])
        if v['curve']:
            vals['Curve'] = (v['curve'][0][0], v['curve'][0][1])
        f = G.pattern(b, o, v['Mode'], made, **vals)
        return f, [C.describe(f)]
    _form('Pattern', 'Repeats a feature in a line, a grid, round an axis or along a curve.', fields, build, ('curve',))


# ================================================================ Curves tab
_PLACE = ('New body', 'Add to body', 'Cut from body')


def _place_body(v, made):
    if v.get('place', 'New body') == 'New body':
        return None
    return _body_now(App.ActiveDocument, made)


def run_sweep():
    doc = _doc()
    fields = [('prof', 'Section(s)', 'pick', [], 'objects'),
              ('path', 'Path', 'pick', [], 'edge'),
              ('frenet', 'Keep the section upright (Frenet)', 'check', True, None),
              ('place', 'Result', 'choice', 'New body', _PLACE)]

    def build(v, made):
        if not v['prof'] or not v['path']:
            raise UserError('Pick the section (closed sketch / circle) and the path.')
        p, ps = v['path'][0]
        f = G.sweep(doc, [o for o, s in v['prof']], p, ps, True, v['frenet'], made, v['place'], _place_body(v, made))
        return f, ['Sweep ready']
    _form('Sweep', 'A closed section moved along a path line.', fields, build)


def run_loft():
    doc = _doc()
    fields = [('prof', 'Sections in order', 'pick', [], 'objects'),
              ('ruled', 'Straight sides', 'check', False, None),
              ('place', 'Result', 'choice', 'New body', _PLACE)]

    def build(v, made):
        if len(v['prof']) < 2:
            raise UserError('Pick 2 or more sections in order.')
        f = G.loft(doc, [o for o, s in v['prof']], True, v['ruled'], False, made, v['place'], _place_body(v, made))
        return f, ['Loft through %d sections' % len(v['prof'])]
    _form('Loft', 'Solid through 2 or more closed sections.', fields, build)


def run_revolve():
    doc = _doc()
    fields = [('prof', 'Profile', 'pick', [(o, []) for o, s in _sel()][:1], 'object'),
              ('axis', 'Axis', 'choice', 'Z', ('X', 'Y', 'Z')),
              ('angle', 'Angle', 'num', 360.0, (1, 360, 15, ' deg')),
              ('place', 'Result', 'choice', 'New body', _PLACE)]

    def build(v, made):
        if not v['prof']:
            raise UserError('Pick the profile.')
        ax = {'X': App.Vector(1, 0, 0), 'Y': App.Vector(0, 1, 0), 'Z': App.Vector(0, 0, 1)}[v['axis']]
        f = G.revolve(doc, v['prof'][0][0], App.Vector(0, 0, 0), ax, v['angle'], made, v['place'], _place_body(v, made))
        return f, ['Revolve %g deg' % v['angle']]
    _form('Revolve', 'Turns a profile round an axis (for a half profile with its own axis line use Shape Maker > '
          'Turned Profile).', fields, build)


def run_thread():
    doc = _doc()
    fields = [('Thread', 'Thread', 'text', 'M12', 'M12, 1/2-13 UNC, 1.25-7 UNC'),
              ('Length', 'Length', 'num', 20.0, MM),
              ('Kind', 'Kind', 'choice', 'Outside', ('Outside', 'Inside')),
              ('LeftHand', 'Left hand', 'check', False, None),
              ('place', 'Result', 'choice', 'New body', _PLACE)]

    def build(v, made):
        f = G.add_part(doc, G.Thread, 'Thread', made, False, Thread=v['Thread'], Length=v['Length'], Kind=v['Kind'],
                       LeftHand=v['LeftHand'])
        G.place_result(doc, f, v['place'], _place_body(v, made), made)
        return f, [C.describe(f)]
    _form('Helix / Thread', 'Real modelled thread (heavy: use for show parts; for drawings a tapped hole is enough). '
          'Inside makes the cutter: use Result = Cut from body.', fields, build)


def run_pipe():
    doc = _doc()
    fields = [('path', 'Centre line', 'pick', _first('edge'), 'edge'),
              ('Outside', 'Outside diameter', 'num', 20.0, MM),
              ('Inside', 'Inside diameter (0 = bar)', 'num', 14.0, MM)]

    def build(v, made):
        if not v['path']:
            raise UserError('Pick the centre line.')
        o, s = v['path'][0]
        f = G.pipe(doc, o, s, v['Outside'], v['Inside'], made)
        return f, [C.describe(f)]
    _form('Pipe', 'Round pipe or bar along a line, arc or sketch.', fields, build)


def run_surface():
    doc = _doc()
    fields = [('curves', 'Curves in order', 'pick', [], 'objects'),
              ('Method', 'How', 'choice', 'Auto', G.SURF_METHODS),
              ('Thickness', 'Thicken to solid (0 = surface)', 'num', 3.0, MM)]

    def build(v, made):
        if not v['curves']:
            raise UserError('Pick the curves.')
        f = G.curve_surface(doc, [o for o, s in v['curves']], v['Method'], v['Thickness'], made)
        return f, [C.describe(f)]
    _form('Surface from Curves', '2 curves: ruled surface. More: through the curves. One closed boundary: filled. '
          'Give a thickness for a solid.', fields, build)


# ================================================================ Check tab
def run_import():
    from PySide import QtGui
    doc = _doc()
    fn, flt = QtGui.QFileDialog.getOpenFileName(LC.mw(), 'Import & Fix', '',
                                                'CAD files (*.step *.stp *.iges *.igs *.brep *.stl *.dxf);;All files (*)')
    if not fn:
        return
    objs, notes = G.import_file(doc, fn)
    try:
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass
    LC.info('Import & Fix', '%s\n- ' % os.path.basename(fn) + '\n- '.join(notes))


def run_checkfix():
    from PySide import QtGui, QtCore
    doc = App.ActiveDocument
    if doc is None:
        raise UserError('Open a part first.')
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Check & Fix')
    d.setMinimumWidth(560)
    lay = QtGui.QVBoxLayout(d)
    row = QtGui.QHBoxLayout()
    row.addWidget(QtGui.QLabel('Warn for walls thinner than'))
    thin = QtGui.QDoubleSpinBox()
    thin.setRange(0, 1000)
    thin.setSuffix(' mm')
    thin.setValue(prefs().GetFloat('ThinWall', 3.0))
    row.addWidget(thin)
    row.addStretch(1)
    lay.addLayout(row)
    lst = QtGui.QListWidget()
    lay.addWidget(lst, 1)
    st = QtGui.QLabel('')
    st.setWordWrap(True)
    lay.addWidget(st)
    bb = QtGui.QHBoxLayout()
    b1, b2, b3 = QtGui.QPushButton('Check again'), QtGui.QPushButton('Fix selected'), QtGui.QPushButton('Fix all')
    b4 = QtGui.QPushButton('Close')
    for b in (b1, b2, b3, b4):
        bb.addWidget(b)
    lay.addLayout(bb)
    cur = []

    def fill():
        prefs().SetFloat('ThinWall', thin.value())
        lst.clear()
        del cur[:]
        cur.extend(C.check(doc, thin.value()))
        for i in cur:
            it = QtGui.QListWidgetItem(('[fix] ' if i.fix else '') + i.text)
            it.setForeground(QtGui.QColor('#c62828' if i.kind in ('failed', 'invalid', 'split', 'empty body') else '#e0a030'))
            lst.addItem(it)
        st.setText('All good: no problems found.' if not cur else '%d thing(s) to look at. Click one to see it.' % len(cur))

    def show(row):
        if 0 <= row < len(cur):
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(cur[row].obj)
            except Exception:
                pass

    def fix_sel():
        r = lst.currentRow()
        if 0 <= r < len(cur):
            st.setText('\n'.join(C.fix_all([cur[r]])) or 'Nothing to fix automatically - see the line.')
            doc.recompute()
            QtCore.QTimer.singleShot(100, fill)

    def fix_all():
        st.setText('\n'.join(C.fix_all(cur)) or 'Nothing could be fixed automatically.')
        doc.recompute()
        QtCore.QTimer.singleShot(100, fill)
    b1.clicked.connect(fill)
    b2.clicked.connect(fix_sel)
    b3.clicked.connect(fix_all)
    b4.clicked.connect(d.close)
    lst.currentRowChanged.connect(show)
    fill()
    d.setModal(False)
    d.show()
    _KEEP.append(d)


_KEEP = []


def _right():
    from PySide import QtCore
    return QtCore.Qt.RightDockWidgetArea


def _left():
    from PySide import QtCore
    return QtCore.Qt.LeftDockWidgetArea


# ---------------------------------------------------------------- 12. Edit History panel
_HIST = {}


def run_history():
    from PySide import QtGui, QtCore
    mw = LC.mw()
    if _HIST.get('dock') is not None:
        _HIST['dock'].show()
        _HIST['dock'].raise_()
        _HIST['refresh'](True)
        return
    dw = QtGui.QDockWidget('Edit History', mw)
    dw.setObjectName('ASPHistory')
    w = QtGui.QWidget()
    lay = QtGui.QVBoxLayout(w)
    lay.addWidget(QtGui.QLabel('Your steps in order. Click = show it, double-click = change it. Red = failed.'))
    lst = QtGui.QListWidget()
    lay.addWidget(lst, 1)
    dw.setWidget(w)
    mw.addDockWidget(_left(), dw)
    state = {'sig': None, 'objs': []}

    def refresh(force=False):
        if not force and not dw.isVisible():     # r30: closed panel - no work every 1.5 s
            return
        doc = App.ActiveDocument
        if doc is None:
            lst.clear()
            return
        try:
            sig = tuple((o.Name, tuple(getattr(o, 'State', []) or []), o.Label) for o in doc.Objects)
        except Exception:
            sig = None
        if sig == state['sig'] and not force:
            return
        state['sig'] = sig
        lst.clear()
        state['objs'] = []
        for i, (o, text, failed, body) in enumerate(C.history(doc)):
            it = QtGui.QListWidgetItem('%d. %s%s' % (i + 1, text, '   <-- failed' if failed else ''))
            if failed:
                it.setForeground(QtGui.QColor('#e53935'))
                it.setIcon(QtGui.QIcon(icon('checkfix')))
            it.setToolTip('%s (%s)%s' % (o.Label, o.TypeId, (' in ' + body) if body else ''))
            lst.addItem(it)
            state['objs'].append(o)

    def click(row):
        if 0 <= row < len(state['objs']):
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(state['objs'][row])
            except Exception:
                pass

    def dbl(item):
        row = lst.row(item)
        if 0 <= row < len(state['objs']):
            guard('Edit', edit_any, state['objs'][row])
    lst.currentRowChanged.connect(click)
    lst.itemDoubleClicked.connect(dbl)
    t = QtCore.QTimer(dw)
    t.timeout.connect(refresh)
    t.start(1500)
    _HIST.update(dock=dw, refresh=refresh, timer=t)
    refresh(True)
    dw.show()


def edit_any(o):
    if G.finish_size(o) is not None:
        finish_task('ASP_History')
        size_box(o)
        return
    if hasattr(getattr(o, 'Proxy', None), 'PROPS'):
        edit_feature(o)
        return
    finish_task('ASP_History')
    try:
        if not o.ViewObject.doubleClicked():     # opens its own 'Edit' transaction: X undoes only this edit
            raise RuntimeError('no edit')
    except Exception:
        try:
            App.setActiveTransaction('Edit ' + o.Label)
            Gui.ActiveDocument.setEdit(o.Name)
        except Exception:
            run_sizes()


# ---------------------------------------------------------------- edit an ASP feature later
def edit_feature(fp):
    """All the feature's sizes in one window, live: change a number, the part follows."""
    from PySide import QtGui, QtCore
    if G.finish_size(fp) is not None:
        return size_box(fp)
    px = fp.Proxy
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Edit %s' % fp.Label)
    d.setModal(False)
    lay = QtGui.QVBoxLayout(d)
    lay.addWidget(QtGui.QLabel(getattr(px, 'KIND', '') + ': change a value, the part updates.'))
    form = QtGui.QFormLayout()
    old = {}
    st = QtGui.QLabel('')
    st.setWordWrap(True)

    def apply(name, val):
        try:
            LC.undo_step(fp.Document, 'Edit ' + fp.Label,
                         lambda: (G.set_prop(fp, name, val), fp.Document.recompute()))     # r30: Undo works
            if C.is_failed(fp):
                msg = ''
                try:
                    msg = fp.getStatusString()
                except Exception:
                    pass
                st.setStyleSheet('color:#c62828;font-weight:bold')
                st.setText('Cannot make it with this value: %s' % msg)
            else:
                st.setStyleSheet('color:#2e7d32;font-weight:bold')
                st.setText(C.describe(fp))
        except Exception as e:
            st.setStyleSheet('color:#c62828;font-weight:bold')
            st.setText(str(e))
    for t, n, tip, dflt in px.PROPS:
        if n in ('FaceName', 'FacePoint', 'FaceNormal', 'EdgeName', 'EdgePoint', 'SkipPoints') or t.startswith('App::PropertyLink'):
            continue
        v = getattr(fp, n)
        try:
            vv = v.Value
        except Exception:
            vv = v
        old[n] = v
        if t == 'App::PropertyEnumeration':
            w = QtGui.QComboBox()
            w.addItems(fp.getEnumerationsOfProperty(n))
            w.setCurrentIndex(max(0, w.findText(str(v))))
            w.currentIndexChanged.connect(lambda i, n=n, w=w: apply(n, w.currentText()))
        elif t == 'App::PropertyBool':
            w = QtGui.QCheckBox()
            w.setChecked(bool(v))
            w.toggled.connect(lambda on, n=n: apply(n, on))
        elif t in ('App::PropertyString',):
            w = QtGui.QLineEdit(str(v))
            w.editingFinished.connect(lambda n=n, w=w: apply(n, w.text()))
        elif t == 'App::PropertyStringList':
            w = QtGui.QLineEdit(', '.join(v))
            w.editingFinished.connect(lambda n=n, w=w: apply(n, [x.strip() for x in w.text().split(',') if x.strip()]))
        elif t == 'App::PropertyVector':
            continue
        else:
            w = QtGui.QDoubleSpinBox()
            w.setRange(-1e6, 1e6)
            w.setDecimals(0 if 'Integer' in t else 3)
            w.setValue(float(vv))
            w.setSuffix(' deg' if 'Angle' in t else ('' if 'Integer' in t else ' mm'))
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda x, n=n: apply(n, x))
        w.setToolTip(tip)
        form.addRow(n, w)
    lay.addLayout(form)
    if any(n == 'FaceName' for t, n, tip, dd in px.PROPS):
        rp = QtGui.QPushButton('Use the face I clicked now')

        def repick():
            sel = _first('face')
            if not sel:
                st.setText('Click a face on the part first.')
                return
            o, subs = sel[0]
            base = fp.BaseFeature.Shape
            try:
                nm = G.match_element(o.Shape, subs[0], base)
            except Exception as e:
                st.setText(str(e))
                return
            for k, x in G.face_vals(base, nm).items():
                setattr(fp, k, x)
            fp.Document.recompute()
            st.setText('Face changed to %s. %s' % (nm, C.describe(fp)))
        rp.clicked.connect(repick)
        lay.addWidget(rp)
    lay.addWidget(st)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    lay.addWidget(bb)

    def cancel():
        for n, v in old.items():
            try:
                setattr(fp, n, v)
            except Exception:
                pass
        fp.Document.recompute()
        d.close()
    bb.accepted.connect(d.close)
    bb.rejected.connect(cancel)
    d.show()
    _KEEP.append(d)
    return d


# ---------------------------------------------------------------- 9. sizes of the selected feature
_SIZES = {}


def run_sizes():
    """Side panel: the key sizes of what you click, ready to change. 'Show in 3D' puts them beside the part."""
    from PySide import QtGui, QtCore
    mw = LC.mw()
    if _SIZES.get('dock') is not None:
        _SIZES['dock'].show()
        _SIZES['dock'].raise_()
        return
    dw = QtGui.QDockWidget('Sizes', mw)
    dw.setObjectName('ASPSizes')
    w = QtGui.QWidget()
    lay = QtGui.QVBoxLayout(w)
    head = QtGui.QLabel('Click a feature (or a face of it) to see its sizes.')
    head.setWordWrap(True)
    lay.addWidget(head)
    box = QtGui.QWidget()
    form = QtGui.QFormLayout(box)
    lay.addWidget(box)
    show3d = QtGui.QCheckBox('Show the sizes in 3D beside the part')
    show3d.setChecked(prefs().GetBool('Sizes3D', True))
    lay.addWidget(show3d)
    st = QtGui.QLabel('')
    st.setWordWrap(True)
    lay.addWidget(st)
    lay.addStretch(1)
    dw.setWidget(w)
    mw.addDockWidget(_right(), dw)
    state = {'obj': None}

    def target_obj():
        sel = Gui.Selection.getSelectionEx('', 0)
        for s in sel:
            o = s.Object
            # the feature that made the clicked face: the body tip / feature itself
            if o.TypeId == 'PartDesign::Body':
                o = o.Tip
            for sub in s.SubElementNames:
                parts = sub.split('.')
                if len(parts) > 1:
                    x = o.Document.getObject(parts[-2]) if o.Document else None
                    if x is not None:
                        o = x.Tip if x.TypeId == 'PartDesign::Body' else x
            return o
        return None

    def rebuild():
        if not dw.isVisible():          # r30: panel closed - no sizes popping up beside the part
            if state['obj'] is not None:
                state['obj'] = None
                _clear_labels()
            return
        o = target_obj()
        if o is state['obj']:
            return
        state['obj'] = o
        while form.rowCount():
            form.removeRow(0)
        _clear_labels()
        if o is None:
            head.setText('Click a feature (or a face of it) to see its sizes.')
            return
        sizes = C.key_sizes(o)
        head.setText('%s: %s' % (o.Label, C.describe(o)) if sizes else '%s has no sizes to change here.' % o.Label)
        for p, lab, val, unit in sizes:
            sp = QtGui.QDoubleSpinBox()
            sp.setRange(-1e6, 1e6)
            sp.setDecimals(3)
            sp.setValue(val)
            sp.setSuffix(' ' + unit if unit else '')
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda x, p=p, o=o: _set(o, p, x))
            form.addRow(lab, sp)
        if show3d.isChecked():
            _show_labels(o)

    def _set(o, p, x):
        ok = guard('Sizes', C.set_size, o, p, x)
        st.setText('OK - %s' % C.describe(o) if ok else 'That value does not work for %s (red in Edit History).' % o.Label)
        if show3d.isChecked():
            _show_labels(o)
    show3d.toggled.connect(lambda on: (prefs().SetBool('Sizes3D', on), _show_labels(state['obj']) if on else _clear_labels()))
    t = QtCore.QTimer(dw)
    t.timeout.connect(rebuild)
    t.start(500)
    _SIZES.update(dock=dw, timer=t)
    dw.show()


_LABELS = []


def _clear_labels():
    for view, node in _LABELS:
        try:
            view.getSceneGraph().removeChild(node)
        except Exception:
            pass
    del _LABELS[:]


def _show_labels(o):
    _clear_labels()
    if o is None:
        return
    try:
        from pivy import coin
        view = Gui.ActiveDocument.ActiveView
        root = coin.SoSeparator()
        col = coin.SoBaseColor()
        col.rgb = (0.96, 0.65, 0.14)
        root.addChild(col)
        font = coin.SoFont()
        font.size = 16
        root.addChild(font)
        for text, p in C.size_labels(o):
            s = coin.SoSeparator()
            tr = coin.SoTranslation()
            tr.translation = (p.x, p.y, p.z)
            t = coin.SoText2()
            t.string = text
            s.addChild(tr)
            s.addChild(t)
            root.addChild(s)
        view.getSceneGraph().addChild(root)
        _LABELS.append((view, root))
    except Exception as e:
        LC.log('size labels: %s' % e)


# ---------------------------------------------------------------- 7. Model Guide
GUIDE = (('1. Base shape', 'block', 'Start with a block / cylinder, a Shape Maker shape (Ribbed Block, Turned) or a STEP.',
          ('ASP_Block', 'Part_LiteShapeMaker', 'ASP_ImportFix', 'ASP_DrawOnFace')),
         ('2. Cut', 'endcut', 'Cut the ends, slots, pockets, steps and grooves. Click the face, type sizes.',
          ('ASP_EndCut', 'ASP_Slot', 'ASP_Groove', 'ASP_PushPull')),
         ('3. Holes', 'holes', 'Drilled, tapped, helicoil, counterbore. One hole or a bolt pattern.',
          ('ASP_Holes', 'ASP_Library', 'ASP_Pattern')),
         ('4. Finish', 'radiusall', 'Rounds, draft for the foundry, shell, ribs, mirror. Then Check & Fix.',
          ('ASP_RadiusAll', 'ASP_CastDraft', 'ASP_Shell', 'ASP_Rib', 'ASP_MirrorHalf', 'ASP_CheckFix')))
_GUIDE = {}


def _cmd_button(c, big=False):
    from PySide import QtGui, QtCore
    b = QtGui.QToolButton()
    try:
        info = Gui.Command.get(c).getInfo()
        text = (info.get('menuText') or c).replace('&', '')
        pix = info.get('pixmap') or ''
        tip = info.get('toolTip') or text
    except Exception:
        text, pix, tip = c, '', c
    b.setIcon(qicon(pix))
    b.setIconSize(QtCore.QSize(32 if big else 24, 32 if big else 24))
    b.setText(text)
    b.setToolTip(tip)
    b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
    b.setAutoRaise(True)
    b.setMinimumWidth(76)
    b.clicked.connect(lambda checked=False, c=c: (finish_task(c), Gui.runCommand(c)))
    return b


def run_guide():
    """r28: the Model Guide is a small popup of the 4 steps (also the Guide button on the help strip)."""
    import ASPSimple
    ASPSimple.guide_popup()


# ---------------------------------------------------------------- 10. Drawing to Model
_DRAW = {}
_FOCUS = {'w': None}


def _track_focus():
    from PySide import QtGui
    app = QtGui.QApplication.instance()
    if _FOCUS.get('on') or app is None:
        return

    def changed(old, new):
        if new is None:
            return
        dock = _DRAW.get('dock')
        try:
            if dock is not None and dock.isAncestorOf(new):
                return
        except Exception:
            pass
        if isinstance(new, (QtGui.QDoubleSpinBox, QtGui.QSpinBox, QtGui.QLineEdit)):
            _FOCUS['w'] = new
        elif isinstance(new, QtGui.QAbstractSpinBox):
            _FOCUS['w'] = new
    app.focusChanged.connect(changed)
    _FOCUS['on'] = True


def send_value(val):
    """Put a number into the input box you used last (spin box or text box)."""
    from PySide import QtGui
    w = _FOCUS.get('w')
    try:
        if w is not None and w.isVisible():
            if isinstance(w, (QtGui.QDoubleSpinBox, QtGui.QSpinBox)):
                w.setValue(val)
            elif hasattr(w, 'lineEdit') and w.lineEdit() is not None:
                w.lineEdit().setText('%g mm' % val)
                try:
                    w.lineEdit().editingFinished.emit()
                except Exception:
                    pass
            else:
                w.setText('%g' % val)
            w.setFocus()
            return True
    except Exception as e:
        LC.log('send value: %s' % e)
    QtGui.QApplication.clipboard().setText('%g' % val)
    return False


def run_drawing():
    from PySide import QtGui, QtCore
    mw = LC.mw()
    _track_focus()
    if _DRAW.get('dock') is not None:
        _DRAW['dock'].show()
        _DRAW['dock'].raise_()
        return
    dw = QtGui.QDockWidget('Drawing to Model', mw)
    dw.setObjectName('ASPDrawing')
    w = QtGui.QWidget()
    lay = QtGui.QVBoxLayout(w)
    row = QtGui.QHBoxLayout()
    bo = QtGui.QPushButton(QtGui.QIcon(icon('drawing')), 'Open PDF / DXF')
    pg = QtGui.QSpinBox()
    pg.setRange(1, 999)
    pg.setPrefix('page ')
    inch = QtGui.QCheckBox('Inch drawing (x 25.4)')
    row.addWidget(bo)
    row.addWidget(pg)
    row.addWidget(inch)
    lay.addLayout(row)
    help_ = QtGui.QLabel('Click in a size box of any tool first, then click a dimension on the drawing: '
                         'the number goes into that box.')
    help_.setWordWrap(True)
    lay.addWidget(help_)
    scene = QtGui.QGraphicsScene()
    view = QtGui.QGraphicsView(scene)
    view.setRenderHint(QtGui.QPainter.Antialiasing)
    view.setDragMode(QtGui.QGraphicsView.ScrollHandDrag)
    view.setBackgroundBrush(QtGui.QColor('#ffffff'))
    lay.addWidget(view, 3)
    lst = QtGui.QListWidget()
    lst.setToolTip('All numbers on the drawing. Click one to send it.')
    lay.addWidget(lst, 1)
    st = QtGui.QLabel('')
    st.setWordWrap(True)
    lay.addWidget(st)
    dw.setWidget(w)
    mw.addDockWidget(_right(), dw)
    state = {'path': None}

    class Txt(QtGui.QGraphicsSimpleTextItem):
        def mousePressEvent(self, ev):
            pick(self.text())

    def pick(text):
        v = C.parse_dim(text, inch.isChecked())
        if v is None:
            st.setText('"%s" is not a size.' % text)
            return
        ok = send_value(v)
        st.setText(('%s -> %g mm sent to the box.' if ok else '%s -> %g mm copied (click a size box first, then the number).')
                   % (text, v))

    def wheel(ev):
        f = 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        view.scale(f, f)
    view.wheelEvent = wheel

    def load():
        p = state['path']
        if not p:
            return
        scene.clear()
        lst.clear()
        pen = QtGui.QPen(QtGui.QColor('#333333'))
        pen.setWidthF(0)
        texts = []
        try:
            if p.lower().endswith('.pdf'):
                import PdfVector
                with open(p, 'rb') as fh:
                    d = PdfVector.read_page_full(fh.read(), pg.value())
                H = d['wh'][1]
                for sp in d['paths']:
                    path = QtGui.QPainterPath()
                    for k, seg in enumerate(sp):
                        if k == 0:
                            path.moveTo(seg[1][0], H - seg[1][1])
                        if seg[0] == 'L':
                            path.lineTo(seg[2][0], H - seg[2][1])
                        else:
                            path.cubicTo(seg[2][0], H - seg[2][1], seg[3][0], H - seg[3][1], seg[4][0], H - seg[4][1])
                    scene.addPath(path, pen)
                texts = [(t, x, H - y) for t, (x, y) in d.get('texts', [])]
                size = 7.0
            else:
                for kind, pts in C.dxf_lines(p):
                    path = QtGui.QPainterPath()
                    path.moveTo(pts[0][0], -pts[0][1])
                    for q in pts[1:]:
                        path.lineTo(q[0], -q[1])
                    scene.addPath(path, pen)
                texts = [(t, x, -y) for t, x, y in C.dxf_texts(p)]
                size = 3.5
        except Exception as e:
            st.setText('Could not read it: %s' % e)
            return
        n = 0
        for t, x, y in texts:
            it = Txt(t)
            f = it.font()
            f.setPointSizeF(size)
            it.setFont(f)
            v = C.parse_dim(t, inch.isChecked())
            it.setBrush(QtGui.QColor('#c0392b' if v is not None else '#555555'))
            it.setPos(x, y - size)
            it.setCursor(QtCore.Qt.PointingHandCursor)
            scene.addItem(it)
            if v is not None:
                lst.addItem(t)
                n += 1
        view.fitInView(scene.itemsBoundingRect(), QtCore.Qt.KeepAspectRatio)
        st.setText('%d dimension numbers found (red). Click one.' % n)

    def open_():
        fn, flt = QtGui.QFileDialog.getOpenFileName(mw, 'Drawing beside the model', '', 'Drawings (*.pdf *.dxf)')
        if fn:
            state['path'] = fn
            load()
    bo.clicked.connect(open_)
    pg.valueChanged.connect(lambda x: load())
    lst.itemClicked.connect(lambda it: pick(it.text()))
    _DRAW['dock'] = dw
    dw.show()


# ---------------------------------------------------------------- 17. Command search (Space)
def _all_commands():
    out = []
    for c in Gui.listCommands():
        try:
            info = Gui.Command.get(c).getInfo()
            t = (info.get('menuText') or '').replace('&', '')
            if not t:
                continue
            out.append((c, t, info.get('toolTip') or ''))
        except Exception:
            pass
    return out


def run_search():
    from PySide import QtGui, QtCore
    d = QtGui.QDialog(LC.mw(), QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
    d.setMinimumWidth(420)
    lay = QtGui.QVBoxLayout(d)
    ed = QtGui.QLineEdit()
    ed.setPlaceholderText('Type a tool name (hole, end cut, fillet, pad ...) and press Enter')
    lay.addWidget(ed)
    lst = QtGui.QListWidget()
    lay.addWidget(lst)
    items = _all_commands()
    by = dict((c, (t, tip)) for c, t, tip in items)

    def upd(text):
        lst.clear()
        for c in C.rank_commands(text, items, 14):
            t, tip = by[c]
            it = QtGui.QListWidgetItem(t)
            it.setData(QtCore.Qt.UserRole, c)
            it.setToolTip(tip)
            try:
                it.setIcon(qicon(Gui.Command.get(c).getInfo().get('pixmap') or ''))
            except Exception:
                pass
            lst.addItem(it)
        if lst.count():
            lst.setCurrentRow(0)

    def go(*a):
        it = lst.currentItem()
        if it is None:
            return
        c = it.data(QtCore.Qt.UserRole)
        d.close()
        QtCore.QTimer.singleShot(0, lambda: Gui.runCommand(c))

    class Keys(QtCore.QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.KeyPress and ev.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up):
                r = lst.currentRow() + (1 if ev.key() == QtCore.Qt.Key_Down else -1)
                lst.setCurrentRow(max(0, min(lst.count() - 1, r)))
                return True
            return False
    k = Keys(d)
    ed.installEventFilter(k)
    ed.textChanged.connect(upd)
    ed.returnPressed.connect(go)
    lst.itemActivated.connect(go)
    lst.itemClicked.connect(go)
    upd('')
    d.move(QtGui.QCursor.pos() - QtCore.QPoint(200, 20))
    d.show()
    ed.setFocus()
    _KEEP.append(d)


def _in_3d(w):
    k = 0
    while w is not None and k < 8:
        try:
            n = w.metaObject().className()
        except Exception:
            n = ''
        if 'View3DInventor' in n or 'QuarterWidget' in n or 'SoQTQuarterAdaptor' in n:
            return True
        w = w.parentWidget() if hasattr(w, 'parentWidget') else None
        k += 1
    return False


def _typing(w):
    from PySide import QtGui
    return isinstance(w, (QtGui.QLineEdit, QtGui.QTextEdit, QtGui.QPlainTextEdit, QtGui.QAbstractSpinBox, QtGui.QComboBox))


def _asp_active():
    try:
        return Gui.activeWorkbench().name() == WB
    except Exception:
        return False


# ---------------------------------------------------------------- 18. Pie menu
def pie_tools():
    s = prefs().GetString('PieTools', '')
    t = [x for x in s.split(',') if x] if s else list(C.PIE_DEFAULT)
    return (t + list(C.PIE_DEFAULT))[:8]


def show_pie(actions=None):
    """8 tools round the mouse. Middle button: the normal right-click menu."""
    import math
    from PySide import QtGui, QtCore
    pos = QtGui.QCursor.pos()
    w = QtGui.QWidget(LC.mw(), QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
    w.setAttribute(QtCore.Qt.WA_TranslucentBackground)
    R, S = 92, 250
    w.resize(S, S)
    known = Gui.listCommands()
    for i, c in enumerate(pie_tools()):
        if c not in known:
            continue
        b = _cmd_button(c)
        b.setParent(w)
        b.setAutoRaise(False)
        b.setStyleSheet('QToolButton{background:#2b3038;color:#f0f0f0;border:1px solid #f5a623;border-radius:8px;'
                        'padding:2px;font-size:8pt} QToolButton:hover{background:#6b4a12}')
        b.setFixedSize(78, 52)
        a = -math.pi / 2 + i * 2 * math.pi / 8
        b.move(int(S / 2 + R * math.cos(a) - 39), int(S / 2 + R * math.sin(a) - 26))
        b.clicked.connect(w.close)
    mid = QtGui.QToolButton(w)
    mid.setText('Menu')
    mid.setToolTip('The normal right-click menu')
    mid.setFixedSize(52, 52)
    mid.move(int(S / 2 - 26), int(S / 2 - 26))
    mid.setStyleSheet('QToolButton{background:#f5a623;color:#1d2b36;border-radius:26px;font-weight:bold}')

    def menu():
        w.close()
        m = QtGui.QMenu(LC.mw())
        for a in actions or []:
            try:
                if a.isSeparator():
                    m.addSeparator()
                elif a.text():
                    m.addAction(a)
            except Exception:
                pass
        m.addSeparator()
        m.addAction('Pie menu settings...', run_pie_settings)
        m.exec_(pos)
    mid.clicked.connect(menu)
    w.move(pos - QtCore.QPoint(S // 2, S // 2))
    w.show()
    _KEEP.append(w)
    return w


def run_pie_settings():
    from PySide import QtGui
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Pie menu (right-click in 3D)')
    lay = QtGui.QFormLayout(d)
    on = QtGui.QCheckBox('Right-click in the 3D view shows the pie menu')
    on.setChecked(prefs().GetBool('PieMenu', True))
    lay.addRow(on)
    items = sorted(_all_commands(), key=lambda x: x[1])
    combos = []
    for i, c in enumerate(pie_tools()):
        cb = QtGui.QComboBox()
        for cc, t, tip in items:
            cb.addItem(t, cc)
        j = cb.findData(c)
        cb.setCurrentIndex(max(0, j))
        lay.addRow('Tool %d' % (i + 1), cb)
        combos.append(cb)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel | QtGui.QDialogButtonBox.RestoreDefaults)
    lay.addRow(bb)

    def ok():
        prefs().SetBool('PieMenu', on.isChecked())
        prefs().SetString('PieTools', ','.join(cb.itemData(cb.currentIndex()) for cb in combos))
        d.accept()

    def reset():
        prefs().SetString('PieTools', '')
        d.reject()
    bb.accepted.connect(ok)
    bb.rejected.connect(d.reject)
    bb.button(QtGui.QDialogButtonBox.RestoreDefaults).clicked.connect(reset)
    ex = getattr(d, 'exec', None) or d.exec_
    ex()


class _AppFilter(object):
    """Space in the 3D view = command search. A right-click menu in 3D = pie menu (ASP Model only)."""
    obj = None


def install_filters():
    from PySide import QtGui, QtCore
    if _AppFilter.obj is not None:
        return
    app = QtGui.QApplication.instance()

    class F(QtCore.QObject):
        def eventFilter(self, obj, ev):
            try:
                t = ev.type()
                if t in (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress) and ev.key() == QtCore.Qt.Key_Space \
                        and not ev.modifiers() and _asp_active() and prefs().GetBool('SpaceSearch', True):
                    fw = QtGui.QApplication.focusWidget()
                    if fw is not None and not _typing(fw) and _in_3d(fw):
                        if t == QtCore.QEvent.ShortcutOverride:
                            ev.accept()
                            return True
                        if not ev.isAutoRepeat():
                            QtCore.QTimer.singleShot(0, run_search)
                        return True
                if t == QtCore.QEvent.Show and isinstance(obj, QtGui.QMenu) and _asp_active() \
                        and prefs().GetBool('PieMenu', True) and not _PIE.get('skip'):
                    par = obj.parentWidget()
                    if par is not None and _in_3d(par) and _editing_sketch() is None and not _in_edit():
                        acts = list(obj.actions())
                        QtCore.QTimer.singleShot(0, obj.close)
                        QtCore.QTimer.singleShot(10, lambda acts=acts: show_pie(acts))
            except Exception:
                pass
            return False
    _AppFilter.obj = F(app)
    app.installEventFilter(_AppFilter.obj)


_PIE = {}


def _in_edit():
    try:
        return Gui.ActiveDocument is not None and Gui.ActiveDocument.getInEdit() is not None
    except Exception:
        return False


# ================================================================ 14. ribbon tabs, 15. smart toolbar
TABS = (
    # r28: 4 tabs (Shape = Shape + Curves, Cut = Cut + Holes, Finish = Finish + Check, Drawing) + the Sketch tools,
    # which show by themselves while a sketch is open. One entry point per tool: Cylinder -> Block,
    # Ribbed/Turned/2 Views -> Shape Maker, Fuse/Cut/Common -> Combine Bodies, Model Guide -> help strip,
    # PD Revolution -> Revolve, PD Hole -> Holes, PD Linear/Polar Pattern -> Pattern, PD AdditivePipe/Loft -> Sweep / Loft.
    ('Shape', ('PartDesign_Body', 'ASP_Block', 'Part_LiteShapeMaker', 'ASP_DrawOnFace', 'ASP_SketchOnFace',
               'ASP_ImportFix', 'ASP_Sweep', 'ASP_Loft', 'ASP_Revolve', 'ASP_Combine', 'ASP_Thread', 'ASP_Pipe',
               'ASP_Surface', 'PartDesign_SubtractivePipe', 'Part_LiteBlend')),
    ('Cut', ('ASP_EndCut', 'ASP_Slot', 'ASP_Groove', 'ASP_PushPull', 'ASP_RepeatLast', 'PartDesign_Pad', 'PartDesign_Pocket',
             'ASP_Holes', 'ASP_Pattern', 'ASP_Library', 'ASP_LibrarySave', 'PartDesign_Groove', 'Part_LiteTaper')),
    ('Finish', ('ASP_RadiusAll', 'ASP_ChamferAll', 'PartDesign_Fillet', 'PartDesign_Chamfer', 'ASP_CastDraft', 'ASP_Shell',
                'ASP_MirrorHalf', 'ASP_CheckFix', 'ASP_History', 'ASP_Sizes', 'Std_Measure', 'ASP_Rib',
                'PartDesign_Mirrored', 'Part_LiteRawCasting', 'Part_LiteShopTools', 'Part_CheckGeometry',
                'Part_Lite3DSection', 'ASP_PieSettings', 'ASP_HelpStrip')),
    ('Drawing', ('ASP_DrawingHelper', 'TechDraw_PageDefault', 'TechDraw_LiteView', 'TechDraw_LiteSection',
                 'TechDraw_Dimension', 'TechDraw_LiteFit', 'TechDraw_LiteBalloon', 'TechDraw_Hatch',
                 'TechDraw_PageTemplate', 'TechDraw_LiteBatchExport', 'Part_LiteOpSheet')),
    ('Sketch', ('ASP_SnapEdges', 'ASP_TypedPoint', 'ASP_CloseSketch',
                'Sketcher_CreatePolyline', 'Sketcher_CreateLine', 'Sketcher_CreateRectangle', 'Sketcher_CreateCircle',
                'Sketcher_CreateArc', 'Sketcher_CreateSlot', 'Sketcher_CreateFillet', 'Sketcher_Trimming',
                'Sketcher_Projection', 'Sketcher_External', 'Sketcher_Dimension', 'Sketcher_ConstrainCoincidentUnified',
                'Sketcher_ConstrainCoincident', 'Sketcher_ConstrainHorizontal', 'Sketcher_ConstrainVertical',
                'Sketcher_ToggleConstruction', 'Sketcher_ValidateSketch', 'Sketcher_LeaveSketch')),
)
VISIBLE_TABS = ('Shape', 'Cut', 'Finish', 'Drawing')
OLD_TAB = {'Curves': 'Shape', 'Holes': 'Cut', 'Check': 'Finish'}
# rarely used tools: one "More" dropdown per tab (still in the ASP Model menu and Space search)
MORE = {
    'Shape': ('ASP_Thread', 'ASP_Pipe', 'ASP_Surface', 'PartDesign_SubtractivePipe', 'Part_LiteBlend', 'ASP_Combine'),
    'Cut': ('ASP_Library', 'ASP_LibrarySave', 'PartDesign_Groove', 'Part_LiteTaper'),
    'Finish': ('ASP_Rib', 'PartDesign_Mirrored', 'Part_LiteRawCasting', 'Part_CheckGeometry', 'Part_Lite3DSection',
               'ASP_PieSettings', 'ASP_HelpStrip'),
    'Drawing': ('TechDraw_Hatch', 'TechDraw_PageTemplate', 'TechDraw_LiteBatchExport', 'Part_LiteOpSheet'),
    'Sketch': ('Sketcher_Projection', 'Sketcher_External', 'Sketcher_ConstrainCoincident', 'Sketcher_ToggleConstruction',
               'Sketcher_ValidateSketch'),
}


def bar_cmds(t):
    return [c for c in dict(TABS).get(t, ()) if c not in MORE.get(t, ())]


def _more_button(tb, t):
    """'More' dropdown at the end of a tab bar."""
    from PySide import QtGui
    if not MORE.get(t):
        return
    for x in tb.findChildren(QtGui.QToolButton, 'ASPMore'):
        if x.isVisibleTo(tb) or tb.widgetForAction(tb.actions()[-1]) is x:
            return                  # FreeCAD clears workbench bars on a workbench switch: add it again then
    b = QtGui.QToolButton(tb)
    b.setObjectName('ASPMore')
    b.setText('More')
    b.setToolTip('Tools used less often')
    b.setPopupMode(QtGui.QToolButton.InstantPopup)
    b.setToolButtonStyle(QtCore_().Qt.ToolButtonTextOnly)
    b.setStyleSheet('QToolButton{font-weight:bold;padding:4px 10px}')
    m = QtGui.QMenu(b)
    known = Gui.listCommands()
    for c in MORE[t]:
        if c not in known:
            continue
        try:
            info = Gui.Command.get(c).getInfo() or {}
        except Exception:
            info = {}
        a = m.addAction(qicon(info.get('pixmap') or ''), (info.get('menuText') or c).replace('&', ''))
        a.setToolTip(info.get('toolTip') or '')
        a.triggered.connect(lambda checked=False, c=c: (finish_task(c), Gui.runCommand(c)))
    b.setMenu(m)
    tb.addWidget(b)


def QtCore_():
    from PySide import QtCore
    return QtCore


LITE_BARS = ('LiteToolbar', 'LiteDrawingToolbar', 'Custom_Lite', 'Custom_LiteDrawing', 'Lite', 'Lite Drawing')
_RIB = {'tab': None, 'timer': None, 'prev': None}


def tab_bar_name(t):
    return 'ASP ' + t


def _bars(mw):
    from PySide import QtGui
    out = {}
    for tb in mw.findChildren(QtGui.QToolBar):
        out.setdefault(tb.objectName(), tb)
        out.setdefault(tb.windowTitle(), tb)
    return out


def hide_lite_bars(mw=None):
    from PySide import QtGui
    mw = mw or LC.mw()
    for tb in mw.findChildren(QtGui.QToolBar):
        n, t = tb.objectName(), tb.windowTitle()
        base = tb.property('liteMoreOf')
        if n in LITE_BARS or t in LITE_BARS or (base and base in LITE_BARS):
            tb.hide()


def show_tab(name):
    from PySide import QtGui
    mw = LC.mw()
    bars = _bars(mw)
    try:
        import ASPSimple
        if ASPSimple.simple_on() and name != 'Sketch':
            _RIB['tab'] = name
            ASPSimple.apply_simple(mw)
            return
    except ImportError:
        pass
    _RIB['tab'] = name
    if name != 'Sketch' or not _editing_sketch():
        prefs().SetString('Tab', name)
    for t, cmds in TABS:
        tb = bars.get(tab_bar_name(t))
        if tb is None:
            continue
        for x in LC._extra_bars(tb):
            x.hide()
        if t != name:
            tb.hide()
    tb = bars.get(tab_bar_name(name))
    if tb is not None:
        tb.show()
        try:
            if not mw.toolBarBreak(tb):
                mw.insertToolBarBreak(tb)
        except Exception:
            pass
    tabs = _RIB.get('tabs')
    if tabs is not None:
        names = list(VISIBLE_TABS)
        if name in names and tabs.currentIndex() != names.index(name):
            tabs.blockSignals(True)
            tabs.setCurrentIndex(names.index(name))
            tabs.blockSignals(False)


def ribbon_on():
    from PySide import QtGui, QtCore
    mw = LC.mw()
    if mw is None:
        return
    if not _asp_active():
        return
    _RIB['on'] = True
    hide_lite_bars(mw)
    bars = _bars(mw)
    tabbar = bars.get('ASPTabs')
    if tabbar is None:
        tabbar = QtGui.QToolBar('ASP Model tabs', mw)
        tabbar.setObjectName('ASPTabs')
        tabs = QtGui.QTabBar()
        for t in VISIBLE_TABS:
            tabs.addTab(t)
        tabs.setExpanding(False)
        tabs.setStyleSheet('QTabBar::tab{padding:4px 14px;font-weight:bold} QTabBar::tab:selected{color:#f5a623}')
        tabs.currentChanged.connect(lambda i: show_tab(VISIBLE_TABS[i]))
        tabbar.addWidget(tabs)
        sbtn = QtGui.QPushButton('  Simple Mode  ')
        sbtn.setStyleSheet('QPushButton{color:#202020;background:#f5a623;font-weight:bold;padding:3px 10px}')
        sbtn.setToolTip('Big everyday buttons only (press Simple Mode again on that bar to come back)')
        sbtn.clicked.connect(lambda: guard('Simple Mode', run_simple_mode))
        tabbar.addWidget(sbtn)
        mw.addToolBarBreak(QtCore.Qt.TopToolBarArea)
        mw.addToolBar(QtCore.Qt.TopToolBarArea, tabbar)
        _RIB['tabs'] = tabs
        smart = QtGui.QToolBar('Smart tools', mw)
        smart.setObjectName('ASPSmart')
        smart.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        smart.setIconSize(QtCore.QSize(20, 20))
        mw.addToolBar(QtCore.Qt.TopToolBarArea, smart)
        _RIB['smart'] = smart
    tabbar.show()
    if _RIB.get('smart') is not None:
        _RIB['smart'].show()
    # each tab's toolbar on its own row under the tabs
    for t, cmds in TABS:
        tb = bars.get(tab_bar_name(t))
        if tb is None:
            continue
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        tb.setIconSize(QtCore.QSize(24, 24))
        try:
            _more_button(tb, t)
        except Exception as e:
            _RIB['more_err'] = '%s: %s' % (t, e)
            LC.log('More button %s: %s' % (t, e))
    st = OLD_TAB.get(prefs().GetString('Tab', 'Shape'), prefs().GetString('Tab', 'Shape'))
    show_tab(st if st in VISIBLE_TABS else 'Shape')
    smart_on()
    keep_sketch_here()
    install_filters()
    try:
        import ASPSimple
        ASPSimple.on()
    except Exception as e:
        LC.log('simple mode: %s' % e)
    LC.install_toolbar_fit(mw)
    if _RIB.get('timer') is None:
        tm = QtCore.QTimer(mw)
        tm.timeout.connect(_watch_edit)
        tm.start(700)
        _RIB['timer'] = tm


def ribbon_off():
    from PySide import QtGui
    mw = LC.mw()
    if mw is None:
        return
    _RIB['on'] = False
    for tb in mw.findChildren(QtGui.QToolBar):
        n = tb.objectName()
        base = tb.property('liteMoreOf') or ''
        if n in ('ASPTabs', 'ASPSmart') or n.startswith('ASP ') or base.startswith('ASP '):
            tb.hide()
    smart_off()
    try:
        import ASPSimple
        ASPSimple.off()
    except Exception:
        pass


def _watch_edit():
    """Editing a sketch: Sketch tab shows by itself; back to the old tab when you leave it.
    Outside ASP Model: its bars stay hidden."""
    if not _asp_active():
        if _RIB.get('on'):
            ribbon_off()
        return
    try:
        import ASPSimple
        ASPSimple.tick()
        ASPSimple.enforce_bars()
    except Exception as e:
        LC.log('draw on face: %s' % e)
    sk = _editing_sketch()
    if sk is not None and _RIB.get('tab') != 'Sketch':
        _RIB['prev'] = _RIB.get('tab')
        show_tab('Sketch')
    elif sk is None and _RIB.get('prev') and _RIB.get('tab') == 'Sketch':
        p = _RIB['prev']
        _RIB['prev'] = None
        show_tab(p)
    hide_lite_bars()


class _SelObs(object):
    def __init__(self):
        self.pending = False

    def _later(self):
        from PySide import QtCore
        if not self.pending:
            self.pending = True
            QtCore.QTimer.singleShot(150, self.run)

    def run(self):
        self.pending = False
        try:
            import ASPSimple
            ASPSimple.check_wait()      # r29: Draw / Repeat Last waiting for a face pick
        except Exception as e:
            LC.log('wait for face: %s' % e)
        if _asp_active():
            keep_sketch_here()
            try:
                if not Gui.Selection.getSelection():
                    import ASPSimple
                    ASPSimple.show_props(False)     # r28: properties only while a double-clicked feature is picked
            except Exception:
                pass
        refresh_smart()

    def addSelection(self, doc, obj, sub, pnt):
        self._later()

    def removeSelection(self, doc, obj, sub):
        self._later()

    def setSelection(self, doc):
        self._later()

    def clearSelection(self, doc):
        self._later()


def smart_on():
    if _RIB.get('obs') is None:
        o = _SelObs()
        Gui.Selection.addObserver(o)
        _RIB['obs'] = o
    refresh_smart()


def smart_off():
    o = _RIB.pop('obs', None)
    if o is not None:
        try:
            Gui.Selection.removeObserver(o)
        except Exception:
            pass


def refresh_smart():
    from PySide import QtGui
    bar = _RIB.get('smart')
    if bar is None:
        return
    kind = C.selection_kind(_sel(), _editing_sketch() is not None)
    bar.clear()
    names = {'face': 'Face picked:', 'edge': 'Edge picked:', 'sketch': 'Sketch picked:', 'edit sketch': 'Sketching:',
             'body': 'Part picked:', 'none': 'Start:'}
    lab = QtGui.QLabel('  %s ' % names.get(kind, ''))
    lab.setStyleSheet('color:#f5a623;font-weight:bold')
    bar.addWidget(lab)
    known = Gui.listCommands()
    shown = dict(TABS).get(_RIB.get('tab') or '', ()) if not _simple() else ()
    for c in C.CONTEXT.get(kind, ()):
        if c not in known or c in shown:     # r28: no second button for a tool already on the tab
            continue
        try:
            for a in Gui.Command.get(c).getAction() or []:
                bar.addAction(a)
        except Exception:
            pass
