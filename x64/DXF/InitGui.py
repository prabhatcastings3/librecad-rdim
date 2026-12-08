# DXF workbench for FreeCAD Lite: LibreCAD-style 2D drafting on FreeCAD's Draft engine. Built by A.S.P.
import os
import FreeCAD
import FreeCADGui

_DXF_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else \
    os.path.join(FreeCAD.getHomePath(), 'Mod', 'DXF')

try:
    import DxfCmds
except Exception as e:
    FreeCAD.Console.PrintWarning('DXF: %s\n' % e)


class DXFWorkbench(FreeCADGui.Workbench):
    MenuText = 'DXF'
    ToolTip = 'LibreCAD style 2D drawing: lines, arcs, trim, offset, layers, DXF open / save. Works with TechDraw.'
    Icon = os.path.join(FreeCAD.getHomePath(), 'Mod', 'DXF', 'dxf.svg')

    def Initialize(self):
        import DxfCmds
        DxfCmds.setup(self)

    def Activated(self):
        import DxfCmds
        DxfCmds.activated()

    def Deactivated(self):
        import DxfCmds
        DxfCmds.deactivated()

    def ContextMenu(self, recipient):
        import DxfCmds
        DxfCmds.context_menu(self, recipient)

    def GetClassName(self):
        return 'Gui::PythonWorkbench'


FreeCADGui.addWorkbench(DXFWorkbench())
