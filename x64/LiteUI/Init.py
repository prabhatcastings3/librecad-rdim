# LiteUI for FreeCAD Lite x64 - Built by A.S.P.
# Init.py runs in its own namespace (functions here cannot see each other),
# so all the logic lives in LiteInit.py, a normal module.
try:
    import LiteInit
    LiteInit.run()
except Exception as e:
    import FreeCAD
    FreeCAD.Console.PrintWarning("LiteUI init: %s\n" % e)
