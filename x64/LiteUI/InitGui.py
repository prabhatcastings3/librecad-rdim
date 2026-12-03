# LiteUI for FreeCAD Lite x64 - Built by A.S.P.
# InitGui.py runs with its own namespace, so all logic lives in LiteUIGui.py (a normal module).
import os
import FreeCAD as App

if os.environ.get("FREECAD_LITE") == "1":
    try:
        import LiteUIGui
        LiteUIGui.start()
    except Exception as e:
        App.Console.PrintLog("LiteUI: %s\n" % e)
