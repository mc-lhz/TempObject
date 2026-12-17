/*
 * IHHInterfaces.h —— 屏幕笔插件接口头文件（静态逆向重建草稿）
 *
 * 用途：路线A（Qt插件宿主复刻）所需的「调用层」，非功能重写。
 * 所有方法声明均来自原版 DLL 的导出符号 / vftable 槽位 / RTTI，
 * 每个方法后用 [来源] 标注证据。 METHOD ORDER 依据 vftable 实测槽位。
 *
 * 编译约束（来自原程序证据）：
 *   - MSVC 2015 (v140), Qt 5.9.0, x86 (ilp32, __thiscall)
 *   - 必须与 Strokes.dll/Foundation.dll 同 ABI，否则 vtable 错位崩溃
 *
 * 状态：DRAFT —— 需在 Windows + MSVC2015 + Qt5.9.0 环境编译验证。
 *       纯虚接口 IHHApplication/IHHControllerManager/IHHActionsManager/IHHCanvas
 *       的方法体不在导出表（header-only ABI），需进一步从原宿主/调试符号补全。
 */
#ifndef IHHINTERFACES_H
#define IHHINTERFACES_H

#include <QtCore/QObject>
#include <QtCore/QString>
#include <QtCore/QStringList>
#include <QtCore/QVariant>
#include <QtCore/QMap>
#include <QtCore/QList>
#include <QtCore/QJsonObject>
#include <QtWidgets/QAction>

// 前向声明：这些类型在原 DLL 导出符号中出现，本头文件仅需指针
class IHHModule;
class IHHPrimitiveItem;
class IHHApplication;
class IHHControllerManager;
class IHHActionsManager;
class IHHCanvas;
class IHHScenario;
class IHHSwitchModuleController;
class IHHFrameGeneralToolController;
class IHHFrameCanvasController;
class IHHFramePluginsController;
class HHIPC;

// 插件 IID（来源：Strokes.dll 字符串，阶段2报告 §二）
// com.hht.qtWhiteBoard.IHHPlugin/1.0
// com.hht.qtWhiteBoard.IHHPluginStrokes/1.0
// com.hht.qtWhiteBoard.IHHModule/1.0
// com.hht.qtWhiteBoard.IHHAction/1.0

/* =========================================================================
 * IHHPlugin —— 插件根接口
 * 证据：StrokesPlugin 与 HHPlugin 的 IHHPlugin vftable 双 DLL 交叉验证
 * 槽位 0-2 = QObject 继承(metaObject/qt_metacast/qt_metacall, 内部符号)
 * 槽位 3-9 = 实测导出函数（顺序精确）
 * 槽位 10-12 = 内部函数；对应 HHPlugin 基类的 getID/getObject/fillCreatorInfo
 * ========================================================================= */
class IHHPlugin
{
public:
    virtual ~IHHPlugin() {}

    // [来源] vftable 槽3, StrokesPlugin::initializationActions, RVA 0x10049d30
    virtual void initializationActions(IHHControllerManager *,
                                       IHHActionsManager *,
                                       IHHCanvas *,
                                       const QString &) = 0;
    // [来源] vftable 槽4, StrokesPlugin::initialization, RVA 0x10049c80
    virtual void initialization(IHHApplication *) = 0;
    // [来源] vftable 槽5, StrokesPlugin::getItem, RVA 0x10048e80
    virtual void getItem(QString, QJsonObject, IHHPrimitiveItem *&) = 0;
    // [来源] vftable 槽6, StrokesPlugin::getModule, RVA 0x10049540
    virtual IHHModule *getModule(QString) = 0;
    // [来源] vftable 槽7, StrokesPlugin::getModuleIDFromItemID, RVA 0x100497c0
    virtual QString getModuleIDFromItemID(QString) = 0;
    // [来源] vftable 槽8, StrokesPlugin::getQActionListFromPluginID, RVA 0x10049be0
    virtual QList<QVariant> getQActionListFromPluginID(QString) = 0;
    // [来源] vftable 槽9, StrokesPlugin::processCommand, RVA 0x1004a350
    virtual QVariant processCommand(QString, QMap<QString, QVariant>) = 0;
    // [来源] vftable 槽10, 内部符号；HHPlugin::getID (Foundation RVA 0x10001560)
    virtual QString getID() = 0;
    // [来源] vftable 槽11, 内部符号；getObject 类方法
    virtual QObject *getObject() = 0;
    // [来源] vftable 槽12, 内部符号；HHPlugin::fillCreatorInfo (Foundation RVA 0x1004f420)
    virtual void fillCreatorInfo(QMap<QString,
        std::function<IHHPrimitiveItem *(QJsonObject)> > &) = 0;
};

/* =========================================================================
 * IHHAction —— 笔型动作接口（屏幕笔的 11 种笔由原 DLL 实现）
 * 证据：HHBrushStrokeAction 的 IHHAction vftable（16 槽）
 *       11 个实现类（HHBrush/Chalk/Fluorescent/GeometryFreehand/Gesture/
 *       Laser/Pai/Smooth/Stamp/TextParaCenter/TextureStrokeAction）
 * 注意：QObject 方法槽 2-3，业务方法槽 4-6 实测导出
 * ========================================================================= */
class IHHAction
{
public:
    virtual ~IHHAction() {}
    // [来源] vftable 槽4, HHBrushStrokeAction::setPropertyInfo, RVA 0x10001f70
    virtual void setPropertyInfo(const QJsonObject &) = 0;
    // [来源] vftable 槽5, propertyInfo (HHTextureStrokeAction 实现体), RVA 0x10007cb0
    virtual QJsonObject propertyInfo() = 0;
    // [来源] vftable 槽6, triggerAction (HHTextureStrokeAction 实现体), RVA 0x1000baa0
    virtual void triggerAction(const QJsonObject &) = 0;
    // [来源] 导出符号 HHBrushStrokeAction::loadDefaultInfo
    virtual void loadDefaultInfo() = 0;
};

/* =========================================================================
 * 以下接口为「宿主必须实现」的回调接口 —— 方法体为 header-only ABI
 * 证据：仅作为参数类型出现在 Strokes.dll 导出符号中，无导出方法体
 *       initialization(IHHApplication*)
 *       initializationActions(IHHControllerManager*, IHHActionsManager*, IHHCanvas*, ...)
 * 状态：方法签名待从原宿主头文件/调试符号补全；此处仅列类型占位。
 *       ★ 这是重写风险最高处 —— 不得猜测实现，须申请补充材料。
 * ========================================================================= */
class IHHApplication       { /* 占位：方法未知，禁止臆造 */ };
class IHHControllerManager { /* 占位：方法未知，禁止臆造 */ };
class IHHActionsManager    { /* 占位：方法未知，禁止臆造 */ };
class IHHCanvas            { /* 占位：方法未知，禁止臆造 */ };
class IHHModule            { /* 占位：方法未知，禁止臆造 */ };

#endif // IHHINTERFACES_H
