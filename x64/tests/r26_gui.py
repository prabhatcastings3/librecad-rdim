# r26 ASP Model GUI test (real FreeCAD window, needs a display: xvfb-run). Built by A.S.P.
# Run: FREECAD_LITE=1 FREECAD_USER_HOME=<empty dir> xvfb-run freecad tests/r26_gui.py
# with LiteUI, QuickSection, DXF, ASPModel in FreeCAD's Mod folder. Results: LITE_GUI_RESULT file.
import os, sys, time, traceback, glob
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide import QtGui, QtCore
R = []
def _flush():
    try: open(os.environ.get('LITE_GUI_RESULT', '/tmp/gui-result.txt'),'w').write('\n'.join(R))
    except Exception: pass
def ok(n, c, d=''):
    R.append('%s  %s  %s' % ('PASS' if c else 'FAIL', n, str(d)[:300])); _flush()
_MG={}
def _modal_guard():
    # r28: a modal pop-up would hang the test: close it and report it
    try:
        w=QtGui.QApplication.activeModalWidget()
        prev=_MG.get('w'); _MG['w']=w; _MG['n']=(_MG.get('n',0)+1) if (w is not None and w is prev) else 0
        if w is not None and w.isVisible() and _MG['n']>=2:
            if True:
                R.append('FAIL modal pop-up closed by test: %s / %s' % (w.windowTitle(), ' '.join(l.text() for l in w.findChildren(QtGui.QLabel))[:200])); _flush()
                w.close()
    except Exception: pass
    QtCore.QTimer.singleShot(3000, _modal_guard)
def _watchdog():
    R.append('FAIL watchdog: test hung'); _flush(); os._exit(0)
QtCore.QTimer.singleShot(3000, _modal_guard)
QtCore.QTimer.singleShot(370000, _watchdog)
def pump(s=1.0):
    t=time.time()
    while time.time()-t<s:
        QtGui.QApplication.processEvents(); time.sleep(0.02)
def form_ok(fn, setup=None, name=''):
    import ASPGui
    n0=len(ASPGui.SM._OPEN)
    ASPGui.guard(name, fn); pump(0.4)
    if len(ASPGui.SM._OPEN)==n0:
        ok(name+' opened', False, R[-1] if R else ''); return None
    f=ASPGui.SM._OPEN[-1]
    if setup: setup(f)
    f.preview(); pump(0.4)
    good=f.ok.isEnabled()
    ok(name+' preview', good, f.status.text())
    if good: f.accept()
    else: f.reject()
    pump(0.4)
    return good
def sel(doc, obj, sub=None):
    Gui.Selection.clearSelection()
    if sub: Gui.Selection.addSelection(doc.Name, obj.Name, sub)
    else: Gui.Selection.addSelection(doc.Name, obj.Name)
    pump(0.2)
def face(shape, nrm):
    best=None
    for i,f in enumerate(shape.Faces):
        try:
            u0,u1,v0,v1=f.ParameterRange; n=f.normalAt((u0+u1)/2,(v0+v1)/2)
        except Exception: continue
        if n.dot(nrm)>0.999:
            d=f.CenterOfMass.dot(nrm)
            if best is None or d>best[0]: best=(d,'Face%d'%(i+1))
    return best[1]
def main():
    import LiteCommon as LC
    LC.info=lambda t,e: R.append('INFO %s %s'%(t,e))
    LC.log=lambda m: R.append('LOG '+m) if 'Shape Maker' in m else None
    LC.fail=lambda t,e,tb=None: R.append('FAILBOX %s %s'%(t,e))
    try:
        ok('start workbench is ASP Model', Gui.activeWorkbench().name()=='ASPModelWorkbench', Gui.activeWorkbench().name())
        pump(2)
        mw=Gui.getMainWindow()
        vis=[tb.objectName() for tb in mw.findChildren(QtGui.QToolBar) if tb.isVisible()]
        ok('Lite bars hidden in ASP', not [n for n in vis if n.startswith('Lite') or n.startswith('Custom_Lite')], vis)
        ok('ASP tabs shown', 'ASPTabs' in vis, vis)
        lab=[w.text() for w in mw.statusBar().findChildren(QtGui.QLabel) if w.objectName()=='LiteVersion']
        ok('version label r31', lab and 'r31' in lab[0], lab)
        sbar=[ (w.metaObject().className(), w.text() if hasattr(w,'text') else '') for w in mw.statusBar().children() if isinstance(w, QtGui.QWidget) and w.isVisible()]
        ok('r28 status bar: no Gesture / units', not [x for x in sbar if 'Gesture' in x[1] or 'Navigation' in x[0] or 'mm' in x[1] or x[0] in ('IndicatorButton','QPushButton')] and lab and 'A.S.P' not in lab[0], sbar)
        ok('r28 two rows: only ASP bars (+ workbench picker) visible', vis and not [n for n in vis if not n.startswith('ASP') and n not in ('Workbench', 'Std_Workbench')], vis)
        wb=[tb for tb in mw.findChildren(QtGui.QToolBar) if tb.objectName() in ('Workbench', 'Std_Workbench')]
        ok('r31 workbench picker shown in ASP Model', not wb or any(tb.isVisible() for tb in wb), [(tb.objectName(), tb.isVisible()) for tb in wb])
        ok('r28 4 tabs', ASPGui_tabs()==4, ASPGui_tabs())
        st=mw.findChild(QtGui.QWidget, 'ASPStart')
        ok('r28 start screen buttons', st is not None and st.isVisible() and len(st.findChildren(QtGui.QPushButton))==3)
        import ASPSimple
        ok('r28 properties hidden, tree shown', not [w for w in ASPSimple._prop_views(mw) if w.isVisible()], len(ASPSimple._prop_views(mw)))
        ok('r28 NaviCube on', App.ParamGet('User parameter:BaseApp/Preferences/View').GetBool('ShowNaviCube', False))
        ok('r28 fresh start: no Simple bar, no Model Guide dock', 'ASP Simple' not in vis and not [d for d in mw.findChildren(QtGui.QDockWidget) if d.objectName()=='ASPModelGuide' and d.isVisible()], vis)
        r30_nodoc(mw)
        import ASPGui, ASPGeo as G, ASPCheck as C
        V=App.Vector
        doc=App.newDocument('T'); pump(0.5)
        b=G.basic_shape(doc,'Block',None,Length=200,Width=100,Height=50); body=G.body_of(b); doc.recompute()
        top=face(body.Tip.Shape, V(0,0,1)); sel(doc, body.Tip, top)
        form_ok(ASPGui.run_slot, None, 'slot')
        top=face(body.Tip.Shape, V(0,0,1)); sel(doc, body.Tip, top)
        form_ok(ASPGui.run_pushpull, lambda f: f.w['Distance'].setValue(-3), 'push pull')
    except Exception:
        R.append('FAIL exception ' + traceback.format_exc())
    try:
        import Part
        ln=doc.addObject('Part::Feature','GLine'); ln.Shape=Part.LineSegment(V(0,25,47),V(200,25,47)).toShape(); doc.recompute()
        sel(doc, ln, 'Edge1')
        form_ok(ASPGui.run_groove, None, 'groove')
        Gui.Selection.clearSelection()
        Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body)
        form_ok(ASPGui.run_radiusall, lambda f: f.w['Radius'].setValue(1), 'radius all')
        ASPGui.guard('draft', ASPGui.run_castdraft); pump(0.4); f=ASPGui.SM._OPEN[-1]; f.preview(); pump(0.4)
        ok('draft after rounds gives a plain message', 'before rounding' in f.status.text(), f.status.text()); f.reject(); pump(0.3)
        b2=G.basic_shape(doc,'Block',None,Length=80,Width=60,Height=40); body2=G.body_of(b2); doc.recompute()
        sel(doc, body2.Tip, face(body2.Tip.Shape, V(0,0,1)))
        form_ok(ASPGui.run_shell, None, 'shell')
        sel(doc, body2.Tip, face(body2.Tip.Shape, V(0,0,1)))
        form_ok(ASPGui.run_holes, lambda f: (f.w['HoleType'].setCurrentIndex(1), f.w['Thread'].setText('1.25-7 UNC'), f.w['Depth'].setValue(4)), 'holes tapped')
        Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body2)
        form_ok(ASPGui.run_mirrorhalf, None, 'mirror half')
        Gui.Selection.clearSelection(); Gui.Selection.addSelection(body); Gui.Selection.addSelection(body2); pump(0.2)
        form_ok(ASPGui.run_combine, lambda f: f.w['Mode'].setCurrentIndex(0), 'combine')
        holes=[o for o in doc.Objects if o.Name.startswith('Holes')]
        sel(doc, holes[0])
        form_ok(ASPGui.run_pattern, lambda f: (f.w['Count'].setValue(2), f.w['Direction'].setCurrentIndex(1), f.w['Spacing'].setValue(15)), 'pattern')
        c1=doc.addObject('Part::Circle','C1'); c1.Radius=10; c1.Placement.Base=V(0,300,0)
        c2=doc.addObject('Part::Circle','C2'); c2.Radius=20; c2.Placement.Base=V(0,300,50); doc.recompute()
        f=None
        def lp(f):
            for b in f.pbtn.values(): b.setChecked(False)
            f.set_pick('prof', [(c1,[]),(c2,[])])
        form_ok(ASPGui.run_loft, lp, 'loft')
        form_ok(ASPGui.run_thread, lambda f: f.w['Thread'].setText('M10'), 'thread')
        pth=doc.addObject('Part::Feature','PP'); pth.Shape=Part.LineSegment(V(0,500,0),V(100,500,0)).toShape(); doc.recompute()
        sel(doc, pth, 'Edge1')
        form_ok(ASPGui.run_pipe, None, 'pipe')
        l1=doc.addObject('Part::Feature','S1'); l1.Shape=Part.LineSegment(V(0,700,0),V(100,700,0)).toShape()
        l2=doc.addObject('Part::Feature','S2'); l2.Shape=Part.LineSegment(V(0,750,10),V(100,750,10)).toShape(); doc.recompute()
        form_ok(ASPGui.run_surface, lambda f: ([b.setChecked(False) for b in f.pbtn.values()], f.set_pick('curves', [(l1,[]),(l2,[])])), 'surface')
        b3=G.basic_shape(doc,'Block',None,Length=100,Width=100,Height=30); body3=G.body_of(b3); doc.recompute()
        sel(doc, body3.Tip, face(body3.Tip.Shape, V(0,0,1)))
        form_ok(ASPGui.run_library, None, 'library')
        sel(doc, body3.Tip, face(body3.Tip.Shape, V(1,0,0)))
        form_ok(ASPGui.run_endcut, lambda f: f.w['Mode'].setCurrentIndex(1), 'end cut inset')
        bad=[t for o,t,fl,bb in C.history(doc) if fl]
        ok('nothing failed in history', not bad, bad)
        # Easy sketch typed points
        sel(doc, body3.Tip, face(body3.Tip.Shape, V(0,0,1)))
        ASPGui.run_sketch_on_face(); pump(1.0)
        sk=ASPGui._editing_sketch()
        ok('sketch stays in ASP Model', sk is not None and Gui.activeWorkbench().name()=='ASPModelWorkbench', Gui.activeWorkbench().name())
        dock=ASPGui._EASY['dock']; ed=dock.findChild(QtGui.QLineEdit)
        for t in ('10,10','@60,0','@0,30'):
            ed.setText(t); ed.returnPressed.emit(); pump(0.2)
        btn=[b for b in dock.findChildren(QtGui.QPushButton) if b.text()=='Close shape'][0]; btn.click(); pump(0.3)
        doc.recompute()
        ok('typed points made a closed triangle', len(sk.Geometry)==3 and not G.open_ends(sk), len(sk.Geometry))
        Gui.ActiveDocument.resetEdit(); pump(0.5)
        # Space -> command search
        view=Gui.ActiveDocument.ActiveView
        gl=[w for w in mw.findChildren(QtGui.QWidget) if ASPGui._in_3d(w) and w.isVisible()]
        tgt=None
        for w in gl:
            if w.metaObject().className() in ('QOpenGLWidget','QtOpenGL::QOpenGLWidget') or 'OpenGL' in w.metaObject().className():
                tgt=w
        tgt=tgt or (gl[-1] if gl else None)
        n0=len(ASPGui._KEEP)
        if tgt is not None:
            tgt.setFocus(); pump(0.3)
            QtGui.QApplication.focusWidget()
            QtCore.QCoreApplication.postEvent(tgt, QtGui.QKeyEvent(QtCore.QEvent.ShortcutOverride, QtCore.Qt.Key_Space, QtCore.Qt.NoModifier, ' '))
            QtCore.QCoreApplication.postEvent(tgt, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Space, QtCore.Qt.NoModifier, ' '))
            pump(0.6)
        fw=QtGui.QApplication.focusWidget()
        ok('Space opens Find a Tool', len(ASPGui._KEEP)>n0 and isinstance(fw, QtGui.QLineEdit), '%s %s focus=%s' % (tgt.metaObject().className() if tgt else None, len(ASPGui._KEEP)-n0, fw))
        if isinstance(fw, QtGui.QLineEdit):
            fw.setText('end cut'); pump(0.3)
            lst=fw.parent().findChild(QtGui.QListWidget)
            ok('search finds End Cut', lst.count() and lst.item(0).text()=='End Cut', lst.item(0).text() if lst.count() else '')
            fw.parent().close()
        # context menu -> pie
        m=QtGui.QMenu(tgt); m.addAction('Dummy'); 
        QtCore.QTimer.singleShot(50, lambda: None)
        m.popup(QtGui.QCursor.pos()); pump(0.5)
        pies=[w for w in ASPGui._KEEP if isinstance(w, QtGui.QWidget) and w.isVisible() and w.findChildren(QtGui.QToolButton) and len(w.findChildren(QtGui.QToolButton))>=8]
        ok('right-click menu becomes pie', bool(pies) and not m.isVisible(), len(pies))
        for p in pies: p.close()
        # drawing helper with a DXF
        tmpd='/tmp/t26.dxf'
        open(tmpd,'w').write('0\nSECTION\n2\nENTITIES\n0\nLINE\n8\n0\n10\n0\n20\n0\n11\n100\n21\n0\n0\nTEXT\n8\n0\n10\n40\n20\n5\n40\n3.5\n1\n1.250\n0\nENDSEC\n0\nEOF\n')
        ASPGui.run_drawing(); pump(0.3)
        sp=QtGui.QDoubleSpinBox(mw); sp.setRange(0,1000); sp.show(); sp.setFocus(); pump(0.3)
        ASPGui._FOCUS['w']=sp
        dd=ASPGui._DRAW['dock']; chk=dd.findChild(QtGui.QCheckBox); chk.setChecked(True)
        ok('send inch value', ASPGui.send_value(C.parse_dim('1.250', True)) and abs(sp.value()-31.75)<1e-6, sp.value())
        ok('dxf lines', len(C.dxf_lines(tmpd))==1)
        # check & fix with fix
        ASPGui.run_checkfix(); pump(0.5); ok('check & fix ran', True)
        ASPGui.run_sizes(); sel(doc, [o for o in doc.Objects if o.Name.startswith('EndCut')][0]); pump(1.2)
        sd=ASPGui._SIZES['dock']; spins=sd.findChildren(QtGui.QDoubleSpinBox)
        ok('sizes panel lists end cut sizes', len(spins)>=2, len(spins))
        ok('3D size labels', len(ASPGui._LABELS)==1)
        # Lite bars come back in Part Design
        Gui.activateWorkbench('PartDesignWorkbench'); pump(3)
        vis=[tb.objectName() for tb in mw.findChildren(QtGui.QToolBar) if tb.isVisible()]
        ok('Lite bar back in Part Design, ASP hidden', any(n in ('LiteToolbar','Custom_Lite','Lite') for n in vis) and not [n for n in vis if n.startswith('ASP')], vis)
        Gui.activateWorkbench('ASPModelWorkbench'); pump(2.5)
        vis=[tb.objectName() for tb in mw.findChildren(QtGui.QToolBar) if tb.isVisible()]
        ok('back in ASP: tabs, no Lite bars', 'ASPTabs' in vis and not [n for n in vis if n.startswith('Lite')], vis)
        wb=[tb for tb in mw.findChildren(QtGui.QToolBar) if tb.objectName() in ('Workbench', 'Std_Workbench')]
        ok('r31 workbench picker still shown after a switch', not wb or any(tb.isVisible() for tb in wb), [(tb.objectName(), tb.isVisible()) for tb in wb])
        fn='/tmp/t26.FCStd'; doc.saveAs(fn); App.closeDocument(doc.Name); d2=App.openDocument(fn); d2.recompute(); pump(0.5)
        bad=[t for o,t,fl,bb in C.history(d2) if fl]
        r27_gui(d2, mw)
        r28_gui(d2, mw)
        r29_gui(d2, mw)
        r30_gui(d2, mw)
        ok('saved file reopens and recomputes', not bad and any(o.Name.startswith('EndCut') for o in d2.Objects), bad)
    except Exception:
        R.append('FAIL exception ' + traceback.format_exc())
    open(os.environ.get('LITE_GUI_RESULT', '/tmp/gui-result.txt'),'w').write('\n'.join(R))
    os._exit(0)
def r27_gui(doc, mw):
    try:
        import ASPSimple as S, ASPGeo as G
        V=App.Vector
        hd=S._H.get('dock')
        ok('r27 help strip docked at bottom', hd is not None and hd.isVisible() and not hd.isFloating()
           and mw.dockWidgetArea(hd)==QtCore.Qt.BottomDockWidgetArea)
        S.show_help('Holes', 'Drill and tap', S.STEPS['ASP_Holes'], force=True)
        ok('r27 help text', 'Heli-Coil' in S._H['label'].text())
        s0=S.lprefs().GetInt('HelpFont',11); S.font_step(1); ok('r27 A+ saved', S.lprefs().GetInt('HelpFont',11)==s0+1); S.font_step(-1)
        S.toggle_simple(); pump(0.8)
        vis=[tb.objectName() for tb in mw.findChildren(QtGui.QToolBar) if tb.isVisible()]
        ok('r27 simple mode: big bar only', 'ASP Simple' in vis and 'ASPTabs' not in vis and 'ASP Holes' not in vis, vis)
        S.toggle_simple(); pump(0.8)
        vis=[tb.objectName() for tb in mw.findChildren(QtGui.QToolBar) if tb.isVisible()]
        ok('r27 simple mode off: tabs back', 'ASP Simple' not in vis and 'ASPTabs' in vis, vis)
        b=G.basic_shape(doc,'Block',None,Length=100,Width=80,Height=30); body=G.body_of(b); doc.recompute()
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1)))
        sk=S.draw_on_face(); pump(0.8)
        ok('r27 draw on face opens sketch', sk is not None and ASPGui_edit() is not None)
        ok('r27 step text', 'Step 1 of 3' in S._H['label'].text())
        c=sk.getGlobalPlacement().inverse().multVec(body.Tip.Shape.getElement(face(body.Tip.Shape, V(0,0,1))).CenterOfMass)
        G.add_polyline(sk, [(c.x-10,c.y-10),(c.x+10,c.y-10),(c.x+10,c.y+10),(c.x-10,c.y+10)], close=True); doc.recompute()
        def acc():
            d=S._DOF.get('dlg')
            w=QtGui.QApplication.activeModalWidget()
            if d is None and w is not None and w.windowTitle().startswith('Draw on Face'): d=w
            if d is not None: d.accept()
            else: QtCore.QTimer.singleShot(300, acc)
        QtCore.QTimer.singleShot(500, acc)     # r29: armed before the sketch closes (the popup can open within 0.3 s)
        Gui.ActiveDocument.resetEdit(); pump(4.8)
        pads=[o for o in doc.Objects if o.TypeId=='PartDesign::Pad']
        ok('r27 closing the sketch asks Pull/Push and makes Pull out', bool(pads) and pads[-1].Label.startswith('Pull out'), [p.Label for p in pads])
        ok('r30 Draw on Face result is one Undo step', bool(doc.UndoNames) and doc.UndoNames[0]=='Draw on Face', doc.UndoNames[:2])
    except Exception:
        R.append('FAIL r27 exception ' + traceback.format_exc())
def r28_gui(doc, mw):
    try:
        import ASPSimple as S, ASPGui as A
        hd=S._H.get('dock')
        ok('r28 help strip compact (<=60 px, no title bar)', hd is not None and hd.height()<=60 and hd.titleBarWidget() is not None, hd.height() if hd else None)
        ok('r28 hint not on tab row', not [l for l in mw.findChildren(QtGui.QLabel) if 'pie menu' in l.text() and l is not S._H['label']])
        ok('r28 model guide dock not open at start', not [d for d in mw.findChildren(QtGui.QDockWidget) if d.objectName()=='ASPModelGuide' and d.isVisible()])
        allc=[c for t,cc in A.TABS for c in cc]
        ok('r28 no tool twice on the tabs', len(allc)==len(set(allc)), [c for c in set(allc) if allc.count(c)>1])
        bars=A._bars(mw); sb=bars.get(S.SIMPLE_BAR)
        if S.simple_on(): S.toggle_simple(); pump(0.5)
        if sb is not None: sb.show()
        pump(1.6)
        ok('r28 simple bar hidden when Simple Mode off', sb is not None and not sb.isVisible())
        st=mw.findChild(QtGui.QWidget, 'ASPStart'); ok('r28 start screen hidden with a part open', st is None or not st.isVisible())
        tb=A._bars(mw).get(A.tab_bar_name(A._RIB.get('tab') or 'Shape'))
        ok('r28 More dropdown on tab bar', tb is not None and [b for b in tb.findChildren(QtGui.QToolButton) if b.text()=='More'],
           (A._RIB.get('tab'), len(tb.findChildren(QtGui.QToolButton,'ASPMore')) if tb else None, A._RIB.get('more_err'), [b.text() for b in tb.findChildren(QtGui.QToolButton)][-4:] if tb else None))
        m=S.guide_popup(S._H.get('guide')); pump(0.3); ok('r28 guide popup from strip', m.isVisible() and len(m.actions())>8); m.close()
        pads=[o for o in doc.Objects if o.TypeId=='PartDesign::Pad']
        if not pads:
            import ASPGeo as G
            sk=[o for o in doc.Objects if o.TypeId=='Sketcher::SketchObject'][-1]
            pads=[G.sketch_cut(sk, 'Pull out', 5)]; doc.recompute()
        pad=pads[-1]; n=len(doc.Objects)
        A.edit_any(pad); pump(0.8)
        ok('r28 pad edit panel open', bool(Gui.Control.activeDialog()))
        k=len(A.SM._OPEN)
        Gui.runCommand('ASP_Block'); pump(0.8)
        ok('r28 tool B runs on first press, panel A finished', not Gui.Control.activeDialog() and len(A.SM._OPEN)>k and Gui.ActiveDocument.getInEdit() is None)
        ok('r28 earlier feature kept', pad.Document is not None and pad in doc.Objects)
        try: A.SM._OPEN[-1].reject()
        except Exception: pass
        pump(0.4)
        A.edit_any(pad); pump(0.8)
        A._press_task_button(False); pump(0.8)
        ok('r28 one X closes the panel', not Gui.Control.activeDialog())
        doc.recompute()
        ok('r28 X keeps earlier steps', pad in doc.Objects and pad.isValid() and len(doc.Objects)>=n-1, len(doc.Objects)-n)
        b=[o for o in doc.Objects if o.TypeId=='PartDesign::Body'][0]
        sel(doc, b.Tip, face(b.Tip.Shape, App.Vector(0,0,1)))
        S.draw_on_face(); pump(0.6)
        Gui.runCommand('ASP_History'); pump(2.0)
        ok('r28 other tool during Draw on Face: no Pull/Push popup', S._DOF.get('dlg') is None and S._DOF.get('sk') is None and A._editing_sketch() is None)
        for f in list(A.SM._OPEN):
            try: f.reject()
            except Exception: pass
        import LiteUIGui
        pump(1.0)
        tm=[]
        for i in range(6):
            try:
                ed=LiteUIGui.top_menu(mw, 'Edit')
                tm=[x for x in [LiteUIGui._find_theme_menu(ed) if ed is not None else None] if x is not None]
                break
            except RuntimeError:
                pump(0.8)
        ok('r28 Edit > Theme menu', bool(tm) and len(tm[0].actions())==2, ([a.text() for a in tm[0].actions()] if tm else None, [a.text() for a in mw.menuBar().actions()], S._T.get('theme_err')))
        LiteUIGui.switch_theme('FreeCAD'); pump(0.6)
        ok('r28 FreeCAD theme: saved + readable strip', S.lprefs().GetString('Theme','')=='FreeCAD' and '#202020' in S._H['label'].styleSheet())
        LiteUIGui.switch_theme('Graphite'); pump(0.6)
        ok('r28 back to Graphite', S.lprefs().GetString('Theme','')=='Graphite' and '#e8e8e8' in S._H['label'].styleSheet())
    except Exception:
        R.append('FAIL r28 exception ' + traceback.format_exc()); _flush()
def r29_gui(doc, mw):
    try:
        import ASPSimple as S, ASPGui as A, ASPGeo as G
        V=App.Vector
        for f in list(A.SM._OPEN):
            try: f.reject()
            except Exception: pass
        if Gui.ActiveDocument.getInEdit() is not None: Gui.ActiveDocument.resetEdit()
        pump(0.5)
        hd=S._H.get('dock')
        names=[b.text() for b in hd.findChildren(QtGui.QPushButton)] if hd else []
        ok('r29 strip: Undo, Redo, Simple Mode, Theme', 'Undo' in names and 'Redo' in names and 'Theme' in names and any(n.startswith('Simple Mode') for n in names), names)
        sb=S._H.get('simple'); t0=sb.text(); sb.click(); pump(0.8); t1=sb.text(); on=S.simple_on(); sb.click(); pump(0.8)
        ok('r29 strip Simple Mode ON/OFF', t0=='Simple Mode: OFF' and t1=='Simple Mode: ON' and on and not S.simple_on() and sb.text()=='Simple Mode: OFF', (t0,t1))
        def menu(name):
            for i in range(6):
                try:
                    import LiteUIGui
                    m=LiteUIGui.top_menu(mw, name)
                    return [x.text().replace('&','') for x in m.actions()] if m is not None else ['(no menu)']
                except RuntimeError:
                    pump(0.8)
            return ['(menu deleted)']
        ok('r29 View > Simple Mode', 'Simple Mode' in menu('View'), menu('View')[-6:])
        ok('r29 ASP Model > Theme', 'Theme' in menu('ASP Model'), menu('ASP Model')[-4:])
        m=A.run_theme(); pump(0.2); ok('r29 Theme popup', len(m.actions())==2); m.close()
        fin=A.bar_cmds('Finish'); ok('r29 Chamfer next to Radius (Finish tab, Simple bar)', fin[fin.index('ASP_RadiusAll')+1]=='ASP_ChamferAll'
           and S.SIMPLE_CMDS[list(S.SIMPLE_CMDS).index('ASP_RadiusAll')+1]=='ASP_ChamferAll')
        b=G.basic_shape(doc,'Block',None,Length=120,Width=80,Height=40); body=G.body_of(b); doc.recompute()
        Gui.Selection.clearSelection(); Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body)
        A.guard('chamfer', A.run_chamferall); pump(0.5); f=A.SM._OPEN[-1]
        rb=[x for x in f.d.findChildren(QtGui.QPushButton) if x.objectName()=='ASPReady']
        ok('r29 chamfer ready sizes 0.5 / 1 / 2', [x.text() for x in rb]==['0.5 x 45\u00b0','1 x 45\u00b0','2 x 45\u00b0'], [x.text() for x in rb])
        rb[1].click(); pump(0.8)
        ch=[o for o in body.Group if G.finish_size(o) is not None]
        ok('r29 one click: chamfer 1 x 45 made', ch and abs(ch[-1].Radius.Value-1)<1e-9 and ch[-1].Finish=='Chamfer', [o.Label for o in ch])
        if ch:
            A.edit_any(ch[-1]); pump(0.5)
            d=[w for w in A._KEEP if isinstance(w, QtGui.QDialog) and w.objectName()=='ASPSizeBox' and w.isVisible()]
            ok('r29 double-click chamfer: size box only', d and len(d[-1].findChildren(QtGui.QDoubleSpinBox))==1)
            if d:
                d[-1].findChild(QtGui.QDoubleSpinBox).setValue(2)
                [x for x in d[-1].findChildren(QtGui.QPushButton) if x.text()=='OK' or x.text()=='&OK'][0].click(); pump(0.6)
                ok('r29 size box changes the size', abs(ch[-1].Radius.Value-2)<1e-9 and ch[-1].isValid(), ch[-1].Radius.Value)
        # pocket with slant, then Repeat Last on another face
        b=G.basic_shape(doc,'Block',None,Length=200,Width=100,Height=50); body=G.body_of(b); doc.recompute()
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1)))
        form_ok(A.run_slot, lambda f: (f.w['Kind'].setCurrentIndex(0), f.w['Slant'].setValue(5)), 'r29 pocket slant')
        n0=len(body.Group)
        sel(doc, body.Tip, face(body.Tip.Shape, V(1,0,0)))
        A.guard('repeat', A.run_repeat); pump(0.5)
        ok('r29 Repeat Last on a new face', len(body.Group)==n0+1 and body.Tip.isValid() and type(body.Tip.Proxy).__name__=='SlotPocket', body.Tip.Label)
        # Draw: no face yet -> waits, opens on the face click
        Gui.Selection.clearSelection(); pump(0.3)
        r=S.draw_on_face(); pump(0.3)
        ok('r29 Draw with no face: says Click a face', r is None and 'Click a face' in S._H['label'].text() and A._editing_sketch() is None)
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1))); pump(1.0)
        sk=A._editing_sketch()
        ok('r29 Draw opens on the face click', sk is not None)
        if sk is not None:
            dock=A._EASY['dock']; ed=dock.findChild(QtGui.QLineEdit)
            c=sk.getGlobalPlacement().inverse().multVec(body.Tip.Shape.getElement(face(body.Tip.Shape, V(0,0,1))).CenterOfMass)
            for t in ('%g,%g' % (c.x-60, c.y+30), '40', 'R15<-90'):
                ed.setText(t); ed.returnPressed.emit(); pump(0.2)
            ok('r29 typed length + arc by radius', len(sk.Geometry)==2 and 'Arc' in type(sk.Geometry[1]).__name__ and abs(sk.Geometry[0].length()-40)<1e-6, [type(g).__name__ for g in sk.Geometry])
            n=len(A.SM._OPEN)
            Gui.ActiveDocument.resetEdit(); pump(2.0)
            ok('r29 open drawing -> Groove box', len(A.SM._OPEN)>n and 'Groove' in A.SM._OPEN[-1].d.windowTitle())
            if len(A.SM._OPEN)>n:
                f=A.SM._OPEN[-1]
                f.w['Profile'].setCurrentIndex(1); f.w['Radius'].setValue(4); f.w['Depth'].setValue(4)
                f.preview(); pump(0.5); good=f.ok.isEnabled(); ok('r29 round groove along the drawing', good, f.status.text())
                if good: f.accept()
                else: f.reject()
                pump(0.4)
        ok('r29 mm only', App.ParamGet('User parameter:BaseApp/Preferences/Units').GetInt('UserSchema',0)==0)
    except Exception:
        R.append('FAIL r29 exception ' + traceback.format_exc()); _flush()
def _in_menu(menu, act, depth=0):
    for a in menu.actions():
        if a is act: return True
        try:
            if a.menu() is not None and depth<3 and _in_menu(a.menu(), act, depth+1): return True
        except RuntimeError: pass
    return False
def _view_has(mw, act):
    import LiteUIGui
    for i in range(6):
        try:
            m=LiteUIGui.top_menu(mw, 'View'); return m is not None and _in_menu(m, act)
        except RuntimeError: pump(0.8)
    return False
def _on_rows(tb):
    import LiteCommon as LC
    return [a for r in [tb]+LC._extra_bars(tb) if r.isVisible() for a in r.actions()]
def r30_nodoc(mw):
    # r30: with no part open the view tools are greyed: only their buttons may go, never the shared QAction
    try:
        import ASPSimple as S, ASPGui as A
        acts=dict((c, Gui.Command.get(c).getAction()[0]) for c in ('Std_ViewFitAll','Std_ViewFront','Std_ViewTop','Std_ViewRight','Std_ViewIsometric','Std_Undo','Std_Save','Std_Export'))
        fa=acts['Std_ViewFitAll']
        pump(1.6)
        ok('r30 no part, Simple OFF: Fit All QAction visible and in View menu', App.ActiveDocument is None and fa.isVisible() and _view_has(mw, fa), (fa.isVisible(), fa.isEnabled()))
        ok('r30 no part: view / undo / save QActions all visible (shortcuts 0-3, V,F alive)', all(a.isVisible() for a in acts.values()), [c for c,a in acts.items() if not a.isVisible()])
        if not S.simple_on(): S.toggle_simple()
        pump(1.6)
        sb=A._bars(mw).get(S.SIMPLE_BAR)
        on=_on_rows(sb) if sb is not None else []
        ok('r30 no part, Simple ON: greyed Fit All button off the bar, QAction still visible', sb is not None and sb.isVisible() and fa not in on and fa.isVisible() and _view_has(mw, fa), (len(on), fa.isVisible()))
        ok('r30 Simple ON: enabled tools still on the bar', Gui.Command.get('Std_New').getAction()[0] in on, len(on))
        S.toggle_simple(); pump(1.6)
        ok('r30 no part, Simple OFF again: Fit All visible and in View menu', not S.simple_on() and fa.isVisible() and _view_has(mw, fa))
        hd=S._H.get('dock')
        ok('r30 Fit All on the help strip', hd is not None and hd.findChild(QtGui.QPushButton,'ASPFitAll') is not None)
        ok('r30 Report view can be opened (not switched off)', App.ParamGet('User parameter:BaseApp/Preferences/DockWindows/ReportView').GetBool('Enabled', True)
           and bool([d for d in mw.findChildren(QtGui.QDockWidget) if d.objectName()=='Report view']))
    except Exception:
        R.append('FAIL r30 nodoc exception ' + traceback.format_exc()); _flush()
def r30_gui(doc, mw):
    try:
        import ASPSimple as S, ASPGui as A, ASPGeo as G, LiteCommon as LC
        V=App.Vector
        for f in list(A.SM._OPEN):
            try: f.reject()
            except Exception: pass
        if Gui.ActiveDocument.getInEdit() is not None: Gui.ActiveDocument.resetEdit()
        pump(0.5)
        fa=Gui.Command.get('Std_ViewFitAll').getAction()[0]
        # Simple bar on a 1366 px screen: second row, every enabled tool on a row, rows not reshuffled by the timer
        if not S.simple_on(): S.toggle_simple()
        mw.showNormal(); mw.resize(1366, 740); pump(2.0)
        sb=A._bars(mw).get(S.SIMPLE_BAR)
        rows=[r for r in [sb]+LC._extra_bars(sb) if r.isVisible()]
        on=_on_rows(sb)
        want=[a for a in LC.orig_actions(sb) if a.isEnabled()]
        ok('r30 Simple bar fits 1366 px (wraps, nothing lost)', want and all(a in on for a in want) and all(r.sizeHint().width()<=1366 for r in rows) and (fa in on)==fa.isEnabled(),
           (len(rows), [r.sizeHint().width() for r in rows], len(on), len(want), [a.objectName() for a in LC.orig_actions(sb) if not a.isEnabled()]))
        lay=[len(r.actions()) for r in rows]; pump(2.2)
        rows2=[r for r in [sb]+LC._extra_bars(sb) if r.isVisible()]
        ok('r30 Simple rows stay put (tidy timer does not fight the wrap)', lay==[len(r.actions()) for r in rows2] and len(rows2)==len(rows), (lay, [len(r.actions()) for r in rows2]))
        S.toggle_simple(); mw.showMaximized(); pump(1.6)
        ok('r30 Simple OFF: second row hidden too', not [r for r in [sb]+LC._extra_bars(sb) if r.isVisible()])
        # 3D Section bar is not hidden by tidy in ASP Model
        import LineSection3D as LS
        tb=LS.snap_bar(); tb.show(); pump(1.6)
        ok('r30 3D Section bar stays in ASP Model', tb.isVisible())
        tb.hide()
        # Sizes panel closed: no 3D size labels on the next click
        b=G.basic_shape(doc,'Block',None,Length=60,Width=40,Height=20); body=G.body_of(b); doc.recompute()
        A.run_sizes(); sel(doc, body.Tip); pump(1.0)
        A._SIZES['dock'].close(); pump(0.7)
        sel(doc, [o for o in doc.Objects if o.TypeId=='PartDesign::Pad' or o.Name.startswith('EndCut')][0]); pump(1.0)
        ok('r30 Sizes closed: no size labels pop up', not A._LABELS, len(A._LABELS))
        # forgotten 'click a face' wait does not fire much later
        import time
        Gui.Selection.clearSelection(); pump(0.3)
        hit=[]
        S.wait_for_face('Test', lambda: hit.append(1)); S._W['t']=time.time()-S.WAIT_S-5
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1))); pump(0.8)
        ok('r30 old face wait expired', not hit and S._W.get('fn') is None)
        S.wait_for_face('Test', lambda: hit.append(1))
        Gui.Selection.clearSelection(); pump(0.2)
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1))); pump(0.8)
        ok('r30 fresh face wait still runs', hit==[1])
        # Undo: an ASP form result, a size change and Draw on Face are each one Undo step
        u0=len(doc.UndoNames); n0=len(body.Group)
        sel(doc, body.Tip, face(body.Tip.Shape, V(0,0,1)))
        form_ok(A.run_slot, None, 'r30 slot for undo')
        made=body.Tip
        ok('r30 ASP form result is one Undo step', len(doc.UndoNames)==u0+1 and len(body.Group)==n0+1, (doc.UndoNames[:3], len(body.Group)-n0))
        Gui.runCommand('Std_Undo'); pump(0.8); doc.recompute()
        ok('r30 Undo takes the slot away', len(body.Group)==n0 and made not in body.Group, (len(body.Group)-n0, body.Tip.Label))
        Gui.runCommand('Std_Redo'); pump(0.8); doc.recompute()
        ok('r30 Redo brings it back', len(body.Group)==n0+1 and body.Tip.isValid(), body.Tip.Label)
        Gui.Selection.clearSelection(); Gui.ActiveDocument.ActiveView.setActiveObject('pdbody', body)
        A.guard('chamfer', A.run_chamferall); pump(0.5); f=A.SM._OPEN[-1]
        [x for x in f.d.findChildren(QtGui.QPushButton) if x.objectName()=='ASPReady'][0].click(); pump(0.8)
        ch=[o for o in body.Group if G.finish_size(o) is not None][-1]
        A.size_box(ch); pump(0.4)
        dd=[w for w in A._KEEP if isinstance(w, QtGui.QDialog) and w.objectName()=='ASPSizeBox' and w.isVisible()][-1]
        dd.findChild(QtGui.QDoubleSpinBox).setValue(1.5)
        [x for x in dd.findChildren(QtGui.QPushButton) if x.text().replace('&','')=='OK'][0].click(); pump(0.6)
        ok('r30 size box change is one Undo step', abs(ch.Radius.Value-1.5)<1e-9 and doc.UndoNames[:2]==['Chamfer size', 'Chamfer All Edges'], doc.UndoNames[:3])
        Gui.runCommand('Std_Undo'); pump(0.8); doc.recompute()
        ok('r30 Undo puts the old chamfer size back', abs(ch.Radius.Value-0.5)<1e-9, ch.Radius.Value)
        # leaving ASP Model puts every button back
        Gui.activateWorkbench('PartDesignWorkbench'); pump(2.5)
        ok('r30 leaving ASP: no QAction left hidden', fa.isVisible() and not S._T['orig'])
        Gui.activateWorkbench('ASPModelWorkbench'); pump(2.5)
        # DXF Copy puts Draft copy mode off once the command ends
        import DxfCmds
        p=App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft'); p.SetBool('CopyMode', True)
        ok('r30 DXF Copy: copy mode off after it ends', getattr(App,'activeDraftCommand',None) is not None or (DxfCmds._copy_off() and not p.GetBool('CopyMode', True)))
    except Exception:
        R.append('FAIL r30 exception ' + traceback.format_exc()); _flush()
def ASPGui_tabs():
    import ASPGui
    t=ASPGui._RIB.get('tabs'); return t.count() if t is not None else -1
def ASPGui_edit():
    import ASPGui
    return ASPGui._editing_sketch()
QtCore.QTimer.singleShot(6000, main)
