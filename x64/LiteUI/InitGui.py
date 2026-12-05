# LiteUI for FreeCAD Lite x64 - Built by A.S.P.
# InitGui.py runs with its own namespace, so all logic lives in LiteUIGui.py (a normal module).
import os
import FreeCAD as App

try:
    import LiteUIGui
    if os.environ.get("FREECAD_LITE") == "1":
        LiteUIGui.start()
    else:
        LiteUIGui.hint_not_lite()
except Exception as e:
    App.Console.PrintLog("LiteUI: %s\n" % e)
