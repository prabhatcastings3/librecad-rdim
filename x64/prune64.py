# Trim FreeCAD 1.1.3 Windows x64 portable to a Lite build
import os, sys, shutil, glob, fnmatch
import pefile

R = sys.argv[1]
removed_mb = 0


def size(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    t = 0
    for d, _, fs in os.walk(p):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return t


def rm(rel):
    global removed_mb
    for p in glob.glob(os.path.join(R, rel)):
        removed_mb += size(p) / 1048576.0
        if os.path.isdir(p):
            shutil.rmtree(p)
        else:
            os.remove(p)


# 1. Workbenches not needed (kept: Part, PartDesign, Sketcher, TechDraw, Import, Measure,
#    Material, Mesh/MeshPart/Spreadsheet/Draft libs (hidden), Start, Web, Help, Show, Tux)
for m in "AddonManager Assembly BIM CAM Fem Idf Inspection OpenSCAD Plot Points ReverseEngineering Robot Surface Test".split():
    rm("Mod/" + m)
    rm("data/Mod/" + m)
for p in ("AssemblyApp", "AssemblyGui", "CAMSimulator", "area", "PathApp", "PathGui", "PathSimulator",
          "Fem", "FemGui", "Inspection", "InspectionGui", "Points", "PointsGui",
          "ReverseEngineering", "ReverseEngineeringGui", "Robot", "RobotGui", "Surface", "SurfaceGui"):
    rm("lib/%s.pyd" % p)

# 2. Python packages only used by removed workbenches
SP = "bin/Lib/site-packages/"
for pk in ("OCC", "pandas", "ifcopenshell", "scipy", "scipy.libs", "vtkmodules", "vtk.py", "sympy", "debugpy",
           "matplotlib", "mpl_toolkits", "fontTools", "mpmath", "collada", "shapely", "docutils", "aiohttp",
           "pandas*", "scipy-*", "matplotlib-*", "sympy-*", "debugpy-*", "ifcopenshell-*", "OCC*", "vtk-*"):
    rm(SP + pk)
for pk in ("idlelib", "tkinter", "ensurepip", "test", "turtledemo"):
    rm("bin/Lib/" + pk)

# 3. Docs, examples, dev files, debug symbols, dev tools
for x in ("share/doc", "share/gir-1.0", "share/man", "lib/cmake", "lib/vtk-9.3", "lib/pkgconfig", "include",
          "data/examples", "doc", "bin/*.pdb", "lib/*.lib", "bin/*.lib"):
    rm(x)
DEV_EXE = ("ccx gmsh dot unflatten androiddeployqt androiddeployqt6 androidtestrunner assistant designer dumpcpp "
           "dumpdoc idc lconvert linguist lrelease lupdate pixeltool qdbus qdbuscpp2xml qdbusviewer qdbusxml2cpp "
           "qdistancefieldgenerator qdoc qmake qmake6 qml qmldom qmleasing qmlformat qmllint qmlls qmlplugindump "
           "qmlpreview qmlprofiler qmlscene qmltc qmltestrunner qmltime qsb qtdiag qtdiag6 qtpaths qtpaths6 "
           "qtplugininfo svgtoqml testcon windeployqt windeployqt6").split()
for e in DEV_EXE:
    rm("bin/%s.exe" % e)


# 3b. Lite v2 (A.S.P.): Qt developer copy, unused Python packages, caches, extra translations
for x in ("lib/qt6/bin", "lib/qt6/metatypes", "lib/qt6/sbom", "lib/qt6/mkspecs", "lib/qt6/qml",
          "lib/qt6/*.exe", "lib/qt6/*.pdb", "lib/qt6/plugins/qmlls", "lib/qt6/plugins/qmltooling",
          "lib/qt6/plugins/qmllint", "lib/qt6/plugins/designer", "lib/qt6/plugins/sqldrivers",
          "lib/qt6/plugins/help", "share/locale"):
    rm(x)
for pk in ("numpy", "numpy.libs", "numpy-*", "contourpy", "contourpy-*", "opencamlib", "opencamlib-*",
           "pip", "pip-*", "PySide6/*.pyi", "PySide6/Qt3D*", "PySide6/QtQuick*", "PySide6/QtQml*",
           "PySide6/QtCharts*", "PySide6/QtGraphs*", "PySide6/QtDataVisualization*", "PySide6/QtMultimedia*",
           "PySide6/QtDesigner*", "PySide6/QtSql*", "PySide6/QtHelp*", "PySide6/QtAxContainer*",
           "PySide6/QtDBus*", "PySide6/QtExampleIcons*", "PySide6/QtWebEngine*", "PySide6/QtPdf*",
           "PySide6/QtLocation*", "PySide6/QtPositioning*", "PySide6/QtBluetooth*", "PySide6/QtNfc*",
           "PySide6/QtSerial*", "PySide6/QtSensors*", "PySide6/QtSpatialAudio*", "PySide6/QtTextToSpeech*",
           "PySide6/QtRemoteObjects*", "PySide6/QtScxml*", "PySide6/QtStateMachine*",
           "PySide6/QtHttpServer*", "PySide6/QtWebSockets*", "PySide6/QtWebChannel*", "PySide6/QtWebView*"):
    rm(SP + pk)
for x in ("Mod/PartDesign/WizardShaft", "Mod/MeshPart/MeshFlatteningCommand.py"):
    rm(x)
for d, ds, _ in os.walk(R, topdown=False):
    for n in ds:
        if n == "__pycache__":
            shutil.rmtree(os.path.join(d, n), ignore_errors=True)

# 4. Big DLL families: delete only if nothing kept links to them
CAND = ("vtk*", "gmsh*", "libclang*", "avcodec*", "avformat*", "avutil*", "avdevice*", "avfilter*", "swscale*",
        "swresample*", "postproc*", "libx265*", "x265*", "svtav1*", "aom*", "dav1d*", "openh264*", "libvpx*",
        "smesh*", "smds*", "stdmeshers*", "driver*", "mefisto*", "netgen*", "nglib*", "med*", "hdf5*", "pcl_*",
        "flann*", "openblas*", "libgfortran*", "liblapack*", "libblas*", "libcblas*", "tkivtk*", "opencv*",
        "libopenblas*", "ifc*", "tbb*", "mkl*", "qt6quick*", "qt6qml*", "qt6designer*",
        "qt63d*", "qt6charts*", "qt6datavis*", "qt6graphs*", "qt6multimedia*", "qt6pdf*", "qt6shadertools*",
        "qt6labs*", "qt6sql*", "qt6help*", "qt6webengine*", "qt6location*", "qt6positioning*")
bindir = os.path.join(R, "bin")
pe_files = []
for d, _, fs in os.walk(R):
    for f in fs:
        if f.lower().endswith((".dll", ".pyd", ".exe")):
            pe_files.append(os.path.join(d, f))
bin_dlls = {f.lower(): os.path.join(bindir, f) for f in os.listdir(bindir) if f.lower().endswith(".dll")}
cand = {n for n in bin_dlls if any(fnmatch.fnmatch(n, c) for c in CAND)}
imports = {}


def imps(p):
    if p not in imports:
        r = []
        try:
            pe = pefile.PE(p, fast_load=True)
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT'],
                                                   pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT']])
            for attr in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
                for e in getattr(pe, attr, []):
                    r.append(e.dll.decode(errors="ignore").lower())
        except Exception:
            pass
        imports[p] = r
    return imports[p]


keep = set()
stack = [p for p in pe_files if os.path.basename(p).lower() not in cand]
seen = set()
while stack:
    p = stack.pop()
    if p in seen:
        continue
    seen.add(p)
    for n in imps(p):
        if n in cand and n not in keep:
            keep.add(n)
            stack.append(bin_dlls[n])
for n in sorted(cand - keep):
    rm("bin/" + os.path.basename(bin_dlls[n]))
print("Kept (needed):", sorted(keep))
print("Removed MB: %.0f" % removed_mb)
