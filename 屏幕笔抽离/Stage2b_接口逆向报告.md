# 阶段 2b：接口 vtable 静态逆向报告 —— 屏幕笔

> 纯静态分析，未写任何功能实现。路线A（Qt插件宿主复刻）的接口层取证。

## 一、做了什么

1. 提取 50 个 DLL 的全部导出符号，定位含 IHH 接口的 DLL（Strokes/Foundation/UIElement 等）。
2. 用 llvm-undname 还原 MSVC mangled 符号，锁定 IHHPlugin/IHHAction 接口类及 11 个笔型动作类。
3. 解析 RTTI/vftable（导出符号 `??_7...@@6B...@@@`），按 .text 段精确边界提取虚表槽位。
4. 双 DLL 交叉验证（StrokesPlugin + Foundation::HHPlugin），确认接口方法顺序。
5. 产出接口头文件草稿 + 来源追溯表 + 重写声明。

## 二、核心成果：IHHPlugin 接口 vtable（实测槽位）

| 槽位 | RVA(Strokes) | 反查符号 | 对应接口方法 |
|---|---|---|---|
| 0-2 | 内部 | QObject 继承 | metaObject/qt_metacast/qt_metacall |
| 3 | 0x49d30 | StrokesPlugin::initializationActions | initializationActions(...) |
| 4 | 0x49c80 | StrokesPlugin::initialization | initialization(IHHApplication*) |
| 5 | 0x48e80 | StrokesPlugin::getItem | getItem(QString,QJsonObject,IHHPrimitiveItem*&) |
| 6 | 0x49540 | StrokesPlugin::getModule | getModule(QString)→IHHModule* |
| 7 | 0x497c0 | getModuleIDFromItemID | getModuleIDFromItemID(QString)→QString |
| 8 | 0x49be0 | getQActionListFromPluginID | →QList<QVariant> |
| 9 | 0x4a350 | processCommand | processCommand(QString,QMap<QString,QVariant>) |
| 10-12 | 内部(Foundation交叉) | getID/getObject/fillCreatorInfo | 继承方法 |

Foundation::HHPlugin 的槽 3-9 方法名与顺序完全一致 → **虚表布局可信**。

## 三、IHHAction 接口（11 种笔）

HHBrush/Chalk/Fluorescent/GeometryFreehand/Gesture/Laser/Pai/Smooth/Stamp/TextParaCenter/TextureStrokeAction 共 11 个实现类，均导出 `??_7...@@6BIHHAction@@@`。业务方法槽 4-6：setPropertyInfo / propertyInfo / triggerAction。

## 四、四栏表：阶段 2b 证据追溯

| 来自原程序 | 推断 | 新写胶水代码 | 重写风险 |
|---|---|---|---|
| IHHPlugin 槽3-9 导出符号+vtable（Strokes+Foundation 双验证） | 接口方法顺序可精确还原 | IHHInterfaces.h 声明 | 低——基于实测槽位，非猜测 |
| 11 个 HH*StrokeAction 的 IHHAction vftable | 笔型动作走统一接口 | 宿主触发用 | 无 |
| `qt_plugin_instance`/`qt_plugin_query_metadata` 纯C导出 | QPluginLoader 可加载原 DLL | 宿主加载逻辑 | 低 |
| IHHApplication 等 4 接口无导出方法体 | header-only ABI，宿主需实现回调 | 类型占位 | **高——需补充材料，禁止臆造** |
| HHIPC.dll sendto→127.0.0.1 | 服务替身可行 | UDP 替身 | 低 |

## 五、卡点与申请（按纠偏规则）

**唯一阻塞点**：宿主侧 4 个纯虚接口（IHHApplication/IHHControllerManager/IHHActionsManager/IHHCanvas）的方法体是 header-only，不在导出表中。这是原宿主 HiteAnnotation.exe 缺失的直接后果。

停止编码，申请以下任一补充：
1. 提供原宿主 `HiteAnnotation.exe` 或 π6 的 SDK/头文件；
2. 提供含接口声明的 `.h` / `.pdb` / 调试符号；
3. 授权在有 Windows + MSVC2015 + Qt5.9.0 的环境做动态调试，从运行期 vtable 补全回调签名。

## 六、下一步（待批准）

1. 补全 4 个宿主回调接口的方法签名（需上述材料）；
2. 搭建 MSVC2015 + Qt5.9.0 x86 工具链说明；
3. 编写最小宿主 + QPluginLoader 加载验证（仅验证「能加载并调起」一条主路径）；
4. 等价性测试：触发→绘制一笔→撤销→保存→退出，与原程序对比。

> 当前沙箱为 Linux，无法编译/运行 Windows 程序。实际编译与动态验证须在 Windows 环境进行。
