QT       += core gui widgets
TEMPLATE = lib
CONFIG  += plugin c++17 release
TARGET   = ddim
DEFINES += _USE_MATH_DEFINES
INCLUDEPATH += $$PWD/../lc/librecad/src/plugins
SOURCES += ddim.cpp
HEADERS += ddim.h
OTHER_FILES += ddim.json
include(incl.pri)
