# WpsMonitor.pro - Qt 项目文件
# 用于构建独立的 WPS 放映窗口监听模块
# 替代原 HiteAddInPaiVsto.dll VSTO 端
#
# 构建命令:
#   qmake WpsMonitor.pro
#   nmake / make
#
# 依赖: Qt 5 (X86), Windows SDK

QT += core network widgets
CONFIG += c++17 console
CONFIG -= app_bundle

# 目标文件
TARGET = WpsMonitor.exe
TEMPLATE = app

# 源文件
SOURCES += \
    WpsMonitor.cpp \
    main.cpp

HEADERS += \
    WpsMonitor.h

# Windows 特定库
win32 {
    LIBS += -luser32 -lole32 -lPsapi
}

# 输出目录
DESTDIR = ../build/WpsMonitor
OBJECTS_DIR = ../build/WpsMonitor/.obj
MOC_DIR = ../build/WpsMonitor/.moc
UI_DIR = ../build/WpsMonitor/.ui
RCC_DIR = ../build/WpsMonitor/.rcc

# 定义
DEFINES += UNICODE _UNICODE WIN32_LEAN_AND_MEAN
