# QuickSection add-on: commands live in QuickSectionCmds.py (InitGui runs in its own namespace)
try:
    import QuickSectionCmds
except Exception as e:
    import FreeCAD
    FreeCAD.Console.PrintWarning("QuickSection: %s\n" % e)
