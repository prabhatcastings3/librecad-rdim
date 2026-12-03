# LiteUI for FreeCAD Lite x64 - Built by A.S.P.
# Hides rarely used toolbars, styles the Lite toolbar, and draws the workspace watermark.
import os
import FreeCAD as App
import FreeCADGui as Gui

if os.environ.get("FREECAD_LITE") == "1":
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
            canvas.fill(QtGui.QColor("#16191e"))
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
        for step in (_style_toolbars, _hide_docks, _hide_menus):
            try:
                step(mw)
            except Exception as e:
                App.Console.PrintLog("LiteUI %s: %s\n" % (step.__name__, e))
        try:
            _wm.install()
        except Exception as e:
            App.Console.PrintLog("LiteUI watermark: %s\n" % e)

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
            try:
                if tb.objectName() in LITE_HIDE_TB or tb.windowTitle() in LITE_HIDE_TB:
                    tb.hide()
            except Exception:
                pass

    def _hide_docks(mw):
        from PySide import QtGui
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

    try:
        from PySide import QtCore as _QC

        def _start(n=[0]):
            n[0] += 1
            if _hook():
                _lite_cleanup()
            elif n[0] <= 10:
                _QC.QTimer.singleShot(1000, _start)

        _QC.QTimer.singleShot(1500, _start)
    except Exception as e:
        App.Console.PrintLog("LiteUI start: %s\n" % e)
