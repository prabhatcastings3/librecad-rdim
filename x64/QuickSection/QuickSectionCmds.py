# Quick Section, Cut Line and Complex Section commands - Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui


class QuickSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(App.getHomePath(), 'Mod', 'QuickSection', 'quicksection.svg'),
                'MenuText': 'Quick Section',
                'ToolTip': 'Quick Section: select a view, pick the looking direction, done'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import QuickSectionTool
        QuickSectionTool.run()


Gui.addCommand('TechDraw_QuickSection', QuickSectionCmd())


class CutLineCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(App.getHomePath(), 'Mod', 'QuickSection', 'cutline.svg'),
                'MenuText': 'Cut Line',
                'ToolTip': 'Cut Line: select any view, draw your own polyline section line (for Complex Section)'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import CutLineTool
        CutLineTool.run()


Gui.addCommand('TechDraw_CutLine', CutLineCmd())


class LiteComplexSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(App.getHomePath(), 'Mod', 'QuickSection', 'cutline.svg').replace('cutline', 'complexsection'),
                'MenuText': 'Complex Section',
                'ToolTip': 'Complex Section: select the view (or its Cut Line), pick direction, done'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import ComplexSectionTool
        ComplexSectionTool.run()


Gui.addCommand('TechDraw_LiteComplexSection', LiteComplexSectionCmd())


class LiteSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(App.getHomePath(), 'Mod', 'QuickSection', 'quicksection.svg'),
                'MenuText': 'Section',
                'ToolTip': 'Section: click a view, pick the type (full, half, offset, aligned, detail), click on the drawing'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import SectionWizard
        SectionWizard.run()


Gui.addCommand('TechDraw_LiteSection', LiteSectionCmd())


class TwoViewCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(App.getHomePath(), 'Mod', 'QuickSection', 'twoview.svg'),
                'MenuText': '2 Views to 3D',
                'ToolTip': '2 Views to 3D: pick front + top (or side) as PDF, DXF or sketch, get a 3D solid'}

    def IsActive(self):
        return True

    def Activated(self):
        import TwoViewTo3D
        TwoViewTo3D.run()


Gui.addCommand('Part_LiteTwoView', TwoViewCmd())
