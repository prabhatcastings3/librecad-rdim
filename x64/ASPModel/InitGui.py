# ASP Model workbench for FreeCAD Lite: every 3D modelling tool in one place. Built by A.S.P.
import os
import FreeCAD
import FreeCADGui


class ASPModelWorkbench(FreeCADGui.Workbench):
    MenuText = 'ASP Model'
    ToolTip = 'All 3D modelling in one place: shapes, sketch, cuts, holes, curves, finish, check, drawing'
    Icon = os.path.join(FreeCAD.getHomePath(), 'Mod', 'ASPModel', 'icons', 'aspmodel.svg')

    def Initialize(self):
        import sys
        here = os.path.join(FreeCAD.getHomePath(), 'Mod', 'ASPModel')
        for mod in ('PartGui', 'SketcherGui', 'PartDesignGui', 'TechDrawGui', 'MeasureGui', 'QuickSectionCmds'):
            try:
                __import__(mod)
            except Exception as e:
                FreeCAD.Console.PrintLog('ASP Model: %s not loaded (%s)\n' % (mod, e))
        try:
            import ASPCmds
            import ASPGui
        except Exception as e:
            FreeCAD.Console.PrintError('ASP Model: %s\n' % e)
            return
        known = FreeCADGui.listCommands()
        for t, cmds in ASPGui.TABS:
            self.appendToolbar(ASPGui.tab_bar_name(t), [c for c in ASPGui.bar_cmds(t) if c in known])
            self.appendMenu(['&ASP Model', t], [c for c in cmds if c in known])
        self.appendMenu('&ASP Model', [c for c in ('ASP_SimpleMode', 'ASP_Theme') if c in known])   # r29
        self.appendMenu('&View', [c for c in ('ASP_SimpleMode',) if c in known])
        try:
            import ASPSimple
            self.appendToolbar(ASPSimple.SIMPLE_BAR, [c for c in ASPSimple.SIMPLE_CMDS if c in known])
        except Exception as e:
            FreeCAD.Console.PrintError('ASP Simple: %s\n' % e)

    def Activated(self):
        try:
            from PySide import QtCore
            import ASPGui
            QtCore.QTimer.singleShot(300, ASPGui.ribbon_on)
            QtCore.QTimer.singleShot(1500, ASPGui.ribbon_on)  # after the Lite bars are made
        except Exception as e:
            FreeCAD.Console.PrintLog('ASP Model on: %s\n' % e)

    def Deactivated(self):
        try:
            import ASPGui
            ASPGui.ribbon_off()
        except Exception as e:
            FreeCAD.Console.PrintLog('ASP Model off: %s\n' % e)

    def ContextMenu(self, recipient):
        try:
            import ASPGui
            if recipient == 'View':
                self.appendContextMenu('', ['ASP_CommandSearch', 'ASP_SketchOnFace', 'ASP_PushPull', 'ASP_Holes',
                                            'ASP_EndCut', 'ASP_Sizes', 'Std_Measure'])
            else:
                self.appendContextMenu('', ['ASP_Sizes', 'ASP_History'])
        except Exception:
            pass

    def GetClassName(self):
        return 'Gui::PythonWorkbench'


FreeCADGui.addWorkbench(ASPModelWorkbench())
