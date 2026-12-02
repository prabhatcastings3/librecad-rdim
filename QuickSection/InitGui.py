# -*- coding: utf-8 -*-
import os
import FreeCAD as App
import FreeCADGui as Gui

QS_DIR = os.path.dirname(__file__) if '__file__' in dir() else os.path.join(App.getHomePath(), 'Mod', 'QuickSection')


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
