# LiteUI for FreeCAD Lite x64: hides clutter, loads tools for the Lite toolbar
import os
import FreeCAD as App
import FreeCADGui as Gui

if os.environ.get("FREECAD_LITE") == "1":
    for _mod in ("PartGui", "SketcherGui", "PartDesignGui", "TechDrawGui"):
        try:
            __import__(_mod)
        except Exception as e:
            App.Console.PrintWarning("LiteUI: %s not loaded (%s)\n" % (_mod, e))

    LITE_HIDE_TB = ("Macro", "Help", "Structure", "Macro recording")
    LITE_HIDE_DOCK = ("Python console", "Report view", "Selection view")
    LITE_HIDE_MENU = ("&Macro",)

    def _lite_cleanup(*args):
        try:
            from PySide import QtGui
            mw = Gui.getMainWindow()
            for tb in mw.findChildren(QtGui.QToolBar):
                if tb.objectName() in LITE_HIDE_TB or tb.windowTitle() in LITE_HIDE_TB:
                    tb.hide()
            for dw in mw.findChildren(QtGui.QDockWidget):
                if dw.objectName() in LITE_HIDE_DOCK or dw.windowTitle() in LITE_HIDE_DOCK:
                    dw.hide()
            for act in mw.menuBar().actions():
                if act.text() in LITE_HIDE_MENU:
                    act.setVisible(False)
        except Exception as e:
            App.Console.PrintWarning("LiteUI: %s\n" % e)

    def _lite_later(*args):
        try:
            from PySide import QtCore
            QtCore.QTimer.singleShot(300, _lite_cleanup)
        except Exception:
            pass

    try:
        Gui.getMainWindow().workbenchActivated.connect(_lite_later)
    except Exception as e:
        App.Console.PrintWarning("LiteUI: %s\n" % e)
    _lite_later()
