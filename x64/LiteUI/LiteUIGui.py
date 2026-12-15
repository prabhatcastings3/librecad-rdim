# LiteUI GUI logic for FreeCAD Lite x64 - Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui

for _mod in ("PartGui", "SketcherGui", "PartDesignGui", "TechDrawGui"):
    try:
        __import__(_mod)
    except Exception as e:
        App.Console.PrintWarning("LiteUI: %s not loaded (%s)\n" % (_mod, e))

_BRAND = os.path.join(App.getHomePath(), "Mod", "LiteUI", "brand")

# Rarely used toolbars (their tools stay in the menus)
LITE_HIDE_TB = ("Macro", "Help", "Structure", "Macro recording",
                "Part Design Helper Features", "Part Design Modeling Features",
                "Part Design Dress-Up Features", "Part Design Transformation Features",
                "B-Spline Tools", "Visual Helpers")
LITE_HIDE_DOCK = ("Python console", "Report view", "Selection view")
LITE_HIDE_MENU = ("&Macro",)

def _light():
    return App.ParamGet("User parameter:BaseApp/Preferences/Mod/Lite").GetString("Theme", "Graphite") == "FreeCAD"


def _find_theme_menu(edit):
    for x in edit.actions():
        try:
            if x.menu() is not None and x.menu().objectName() == "LiteThemeMenu":
                return x.menu()
        except RuntimeError:     # a submenu FreeCAD already deleted
            pass
    return None


def top_menu(mw, name):
    """r29: a live top menu by its title (menuBar().actions() can hand back menus FreeCAD already deleted)."""
    from PySide import QtGui
    mb = mw.menuBar()
    for m in mb.findChildren(QtGui.QMenu):
        try:
            if m.parent() is mb and m.title().replace("&", "") == name and m.menuAction() in mb.actions():
                return m
        except RuntimeError:
            continue
    return None


def _theme_menu(mw):
    """r28: Edit > Theme > Lite Graphite / FreeCAD Default (menu only, no toolbar button)."""
    from PySide import QtGui
    edit = None
    try:
        edit = top_menu(mw, "Edit")
        if edit is None or _find_theme_menu(edit) is not None:
            return
    except RuntimeError:     # r29: FreeCAD is rebuilding its menus right now - next tick
        return
    m = QtGui.QMenu("Theme", edit)
    m.setObjectName("LiteThemeMenu")
    grp = None
    cur = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Lite").GetString("Theme", "Graphite")
    for key, text in (("Graphite", "Lite Graphite"), ("FreeCAD", "FreeCAD Default")):
        a = m.addAction(text + ("  (current)" if key == cur else ""))
        a.setCheckable(True)
        a.setChecked(key == cur)
        a.triggered.connect(lambda checked=False, key=key: switch_theme(key))
    edit.addSeparator()
    edit.addMenu(m)


def switch_theme(key):
    from PySide import QtGui
    import LiteInit
    LiteInit.set_theme(key)
    mw = _main_window()
    try:  # live where FreeCAD allows it; the full look comes with the next start
        if hasattr(Gui, "reloadStyleSheet"):
            Gui.reloadStyleSheet()
    except Exception as e:
        App.Console.PrintLog("LiteUI theme reload: %s\n" % e)
    try:
        _wm.paint()
    except Exception:
        pass
    try:
        import ASPSimple
        ASPSimple.font_step(0)      # help strip colours follow the theme
    except Exception:
        pass
    for m in mw.menuBar().findChildren(QtGui.QMenu, "LiteThemeMenu"):
        m.deleteLater()
    from PySide import QtCore
    QtCore.QTimer.singleShot(200, lambda: _theme_menu(mw))
    mw.statusBar().showMessage("Theme: %s. Close and start FreeCAD Lite again for the full look." %
                               ("FreeCAD Default" if key == "FreeCAD" else "Lite Graphite"), 15000)


class _Watermark(object):
    """Centred 'FreeCAD Lite - Built by A.S.P.' mark behind the documents."""

    def __init__(self):
        self.mdi = None
        self.pix = None
        self.filt = None

    def paint(self):
        from PySide import QtGui, QtCore
        if self.mdi is None:
            return
        vp = self.mdi.viewport()
        w, h = max(vp.width(), 10), max(vp.height(), 10)
        canvas = QtGui.QPixmap(w, h)
        canvas.fill(QtGui.QColor("#d9dde2" if _light() else "#16191e"))
        if self.pix is None:
            self.pix = QtGui.QPixmap(os.path.join(_BRAND, "watermark.png"))
        if not self.pix.isNull():
            p = QtGui.QPainter(canvas)
            p.drawPixmap(int((w - self.pix.width()) / 2), int((h - self.pix.height()) / 2), self.pix)
            p.end()
        self.mdi.setBackground(QtGui.QBrush(canvas))

    def install(self):
        from PySide import QtGui, QtCore
        mw = Gui.getMainWindow()
        mdi = mw.findChild(QtGui.QMdiArea)
        if mdi is None:
            return
        if self.mdi is not mdi:
            self.mdi = mdi

            class F(QtCore.QObject):
                def eventFilter(s, obj, ev):
                    if ev.type() == QtCore.QEvent.Resize:
                        QtCore.QTimer.singleShot(0, self.paint)
                    return False

            self.filt = F(mdi)
            mdi.viewport().installEventFilter(self.filt)
        self.paint()

_wm = _Watermark()

_tries = [0]

def _main_window():
    try:
        return Gui.getMainWindow()
    except Exception:
        return None


_LITE_GROUPS = (("PartDesign_Body", "PartDesign_NewSketch", "Part_LiteTwoView"),
    ("PartDesign_Pad", "PartDesign_Pocket", "PartDesign_Hole", "PartDesign_Revolution", "PartDesign_Groove"),
    ("PartDesign_Fillet", "PartDesign_Chamfer", "Part_LiteShapeMaker"),
    ("PartDesign_Mirrored", "PartDesign_LinearPattern", "PartDesign_PolarPattern", "PartDesign_Plane"),
    ("Std_Measure", "Part_Lite3DSection", "TechDraw_LiteSection", "DXF_Links", "Part_LiteShopTools"),
    ("TechDraw_PageDefault", "TechDraw_PageTemplate", "TechDraw_LiteView",
     "TechDraw_Dimension", "TechDraw_LiteSection", "TechDraw_Hatch",
     "TechDraw_LiteFit", "TechDraw_LiteBalloon", "TechDraw_LiteBatchExport"))

def _cmd_icon(pix):
    from PySide import QtGui, QtCore
    import os
    if not pix:
        return QtGui.QIcon()
    cands = [pix] if os.path.isabs(pix) else []
    cands += [":/icons/%s.svg" % pix, ":/icons/%s.png" % pix, ":/icons/%s" % pix]
    for p in cands:
        if QtCore.QFile.exists(p):
            return QtGui.QIcon(p)
    return QtGui.QIcon()

def _fallback_action(c, parent):
    """Button with the command's own icon and name, runs the command."""
    from PySide import QtGui
    import FreeCADGui as Gui
    text, tip, pix = c.split("_", 1)[1], c, ""
    try:
        info = Gui.Command.get(c).getInfo()
        text = (info.get("menuText") or text).replace("&", "")
        tip = info.get("toolTip") or text
        pix = info.get("pixmap") or ""
    except Exception as e:
        App.Console.PrintLog("LiteUI info %s: %s\n" % (c, e))
    a = QtGui.QAction(_cmd_icon(pix), text, parent)
    a.setToolTip(tip)
    a.triggered.connect(lambda checked=False, n=c: Gui.runCommand(n))
    return a

def _make_lite_toolbar(mw):
    """Build the Lite toolbar in code, so it always exists (the param way did not show)."""
    from PySide import QtGui, QtCore
    import FreeCADGui as Gui
    for tb in mw.findChildren(QtGui.QToolBar):
        if tb.objectName() in ("Lite", "LiteToolbar") and tb.actions():
            tb.show()
            return
    for mod in ("PartDesignGui", "TechDrawGui", "MeasureGui", "QuickSectionCmds", "DxfCmds"):
        try:
            __import__(mod)
        except Exception as e:
            App.Console.PrintLog("LiteUI import %s: %s\n" % (mod, e))
    known = Gui.listCommands() if hasattr(Gui, "listCommands") else []

    def new_bar(title, name):
        bar = QtGui.QToolBar(title, mw)
        bar.setObjectName(name)
        bar.setWindowTitle(title)
        if hasattr(mw, "addToolBarBreak"):
            mw.addToolBarBreak(QtCore.Qt.TopToolBarArea)
        mw.addToolBar(QtCore.Qt.TopToolBarArea, bar)
        try:
            mw.insertToolBarBreak(bar)  # own row, so no button is cut off at the right
        except Exception:
            pass
        return bar

    tb = new_bar("Lite", "LiteToolbar")
    first = True
    for grp in _LITE_GROUPS:
        if grp[0] == "TechDraw_PageDefault":
            tb.show()
            tb = new_bar("Lite Drawing", "LiteDrawingToolbar")
            first = True
        if not first:
            tb.addSeparator()
        first = False
        for c in grp:
            added = False
            try:
                cmd = Gui.Command.get(c)
                acts = cmd.getAction() if cmd else []
                for a in acts or []:
                    tb.addAction(a)
                    added = True
            except Exception as e:
                App.Console.PrintLog("LiteUI action %s: %s\n" % (c, e))
            if not added and (not known or c in known):
                tb.addAction(_fallback_action(c, tb))
    tb.show()

def _lite_cleanup(*args):
    from PySide import QtGui, QtCore
    mw = _main_window()
    if mw is None:
        # GUI not ready to hand to Python yet: try again shortly (max 10 times)
        _tries[0] += 1
        if _tries[0] <= 10:
            QtCore.QTimer.singleShot(1000, _lite_cleanup)
        else:
            App.Console.PrintLog("LiteUI: main window not available\n")
        return
    for step in (_make_lite_toolbar, _style_toolbars, _hide_docks, _hide_menus, _theme_menu):
        try:
            step(mw)
        except Exception as e:
            App.Console.PrintLog("LiteUI %s: %s\n" % (step.__name__, e))
    try:
        _wm.install()
    except Exception as e:
        App.Console.PrintLog("LiteUI watermark: %s\n" % e)
    _version_label(mw)
    try:
        import LiteCommon
        LiteCommon.install_toolbar_fit(mw)  # icons / text get smaller so each bar fits in one line
    except Exception as e:
        App.Console.PrintLog("LiteUI fit toolbars: %s\n" % e)
    try:  # r26: ASP Model has its own tabbed bars with all these tools
        if Gui.activeWorkbench().name() == "ASPModelWorkbench":
            import ASPGui
            ASPGui.hide_lite_bars(mw)
    except Exception as e:
        App.Console.PrintLog("LiteUI ASP bars: %s\n" % e)
    if not _checked[0]:
        _checked[0] = True
        _self_test()

def _style_toolbars(mw):
    from PySide import QtGui, QtCore
    tbs = mw.findChildren(QtGui.QToolBar)
    lite = [tb for tb in tbs if tb.objectName() in ("Custom_Lite", "Lite") or tb.windowTitle() == "Lite"]
    for tb in lite:
        tb.show()
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        tb.setIconSize(QtCore.QSize(26, 26))
    if not lite:
        # keep the full Part Design toolbars if the Lite toolbar is missing
        return
    for tb in tbs:
        if tb.objectName() in ("Custom_LiteDrawing", "LiteDrawingToolbar") or tb.windowTitle() == "Lite Drawing":
            tb.show()
            tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            tb.setIconSize(QtCore.QSize(26, 26))
            try:
                if not mw.toolBarBreak(tb):
                    mw.insertToolBarBreak(tb)  # drawing buttons on their own row
            except Exception:
                pass
    for tb in tbs:
        try:
            if tb.objectName() in LITE_HIDE_TB or tb.windowTitle() in LITE_HIDE_TB:
                tb.hide()
        except Exception:
            pass

_docks_hidden = [False]


def _hide_docks(mw):
    """Python console / Report view / Selection view start hidden. r30: once per start only - a Report view
    the user opened is not closed again on every workbench switch."""
    from PySide import QtGui
    if _docks_hidden[0]:
        return
    _docks_hidden[0] = True
    for dw in mw.findChildren(QtGui.QDockWidget):
        try:
            if dw.objectName() in LITE_HIDE_DOCK or dw.windowTitle() in LITE_HIDE_DOCK:
                dw.hide()
        except Exception:
            pass

def _hide_menus(mw):
    for act in mw.menuBar().actions():
        if act.text() in LITE_HIDE_MENU:
            act.setVisible(False)

def _lite_later(*args):
    try:
        from PySide import QtCore
        QtCore.QTimer.singleShot(800, _lite_cleanup)
    except Exception:
        pass

def _hook():
    mw = _main_window()
    if mw is None:
        return False
    try:
        mw.workbenchActivated.connect(_lite_later)
    except Exception as e:
        App.Console.PrintLog("LiteUI hook: %s\n" % e)
    return True

def start():
    from PySide import QtCore as _QC

    def _start(n=[0]):
        n[0] += 1
        if _hook():
            _lite_cleanup()
        elif n[0] <= 10:
            _QC.QTimer.singleShot(1000, _start)

    _QC.QTimer.singleShot(1500, _start)


_checked = [False]


def _lite_version():
    try:
        import LiteCommon
        return LiteCommon.LITE_VERSION
    except Exception:
        return "?"


def _version_label(mw):
    """'FreeCAD Lite 1.1.4-r11' at the bottom right, so you always know which fix is installed."""
    from PySide import QtGui
    sb = mw.statusBar()
    for w in sb.findChildren(QtGui.QLabel):
        if w.objectName() == "LiteVersion":
            return
    lab = QtGui.QLabel("FreeCAD Lite %s" % _lite_version())  # r28: A.S.P. mark stays on the watermark only
    lab.setObjectName("LiteVersion")
    lab.setStyleSheet("color:#f5a623; padding:0 8px;")
    sb.addPermanentWidget(lab)
    try:
        btn = QtGui.QToolButton()
        btn.setObjectName("LiteUpdate")
        btn.setText("Check for Update")
        btn.setToolTip("Download and install the newest FreeCAD Lite add-on from GitHub")
        btn.setAutoRaise(True)
        btn.setStyleSheet("color:#f5a623; padding:0 6px;")

        def _upd():
            import LiteCommon
            LiteCommon.check_update()
        btn.clicked.connect(_upd)
        sb.addPermanentWidget(btn)
    except Exception as e:
        App.Console.PrintLog("LiteUI update button: %s\n" % e)


def _self_test():
    """Check the Lite tools can load; problems go to user\\Lite-log.txt and a status message."""
    bad = []
    for mod in ("LiteCommon", "Planar", "PdfVector", "TwoViewTo3D", "SectionWizard", "QuickSectionTool", "ShapeMaker",
                "ASPGeo", "ASPCheck"):
        try:
            __import__(mod)
        except Exception as e:
            bad.append("%s (%s)" % (mod, e))
    try:
        import importDXF  # noqa
    except Exception as e:
        bad.append("DXF import (%s)" % e)
    try:
        import LiteCommon
        LiteCommon.log("start: Lite %s, FreeCAD %s, problems: %s" %
                       (_lite_version(), ".".join(App.Version()[:3]), "; ".join(bad) or "none"))
        home = os.environ.get("FREECAD_USER_HOME", "")
        if home:
            t = os.path.join(home, "write-test.tmp")
            with open(t, "w") as fh:
                fh.write("ok")
            os.remove(t)
    except Exception as e:
        bad.append("settings folder not writable (%s). Put FreeCAD Lite in C:\\ not Program Files" % e)
    if bad:
        try:
            _main_window().statusBar().showMessage("Lite self-test: " + "; ".join(bad), 30000)
        except Exception:
            pass


def hint_not_lite():
    """Started with FreeCAD.exe instead of FreeCAD-Lite.bat: say how to get the Lite tools."""
    from PySide import QtCore

    def _show(n=[0]):
        mw = _main_window()
        if mw is None:
            n[0] += 1
            if n[0] < 10:
                QtCore.QTimer.singleShot(1000, _show)
            return
        mw.statusBar().showMessage("This is plain FreeCAD. For FreeCAD Lite tools start FreeCAD-Lite.bat "
                                   "(or the FreeCAD Lite desktop shortcut).", 60000)
    QtCore.QTimer.singleShot(3000, _show)
