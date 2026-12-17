# Wine 环境配置说明 —— 屏幕笔抽离项目

> 目的：在 Linux 沙箱内运行 x86 Windows 组件，验证原版 DLL 的加载与插件入口。
> 完成时间：配置并实测通过。

## 一、环境构成

| 组件 | 版本/值 | 说明 |
|---|---|---|
| 操作系统 | Ubuntu 24.04 x86_64 | 宿主 |
| Wine | 9.0 (wine32:i386) | 运行 32 位 Windows 程序 |
| Wine prefix 架构 | **win32（32 位）** | 必须 32 位——核心 DLL 全是 x86 |
| prefix 路径 | `./wineprefix/` | 项目内隔离 |
| 虚拟显示 | Xvfb `:99`，1920x1080x24 | GUI 程序需要 |
| MinGW 编译器 | i686-w64-mingw32-gcc 13.2.0 | 编译 32 位验证探针 |
| 运行封装脚本 | `./wine_run.sh` | 封装所有环境变量 |

## 二、安装与初始化步骤（可复现）

```bash
# 1. 启用 i386 架构
sudo dpkg --add-architecture i386
sudo apt-get update
sudo apt-get install -y wine32 wine xvfb gcc-mingw-w64-i686

# 2. 初始化 32 位 prefix（非交互）
export WINEARCH=win32
export WINEPREFIX=./wineprefix
export WINEDLLOVERRIDES="mscoree,mshtml="
wineboot -u

# 3. 启动虚拟显示（后台服务）
Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp &

# 4. 运行封装（wine_run.sh 已封装以下变量）
export DISPLAY=:99
```

## 三、验证结果（实测）

| 验证项 | 结果 | 证据 |
|---|---|---|
| Wine 运行 x86 cmd | ✅ `WINE_X86_OK` | wine cmd |
| prefix 位数 | ✅ 32BIT（无 syswow64） | 文件系统检查 |
| Xvfb 显示 | ✅ 1920x1080 | xdpyinfo |
| 加载 Qt5Core.dll | ✅ LOAD_OK | 探针 |
| **加载 Strokes.dll** | ✅ LOAD_OK，`qt_plugin_instance=0x778d02c0` | 探针 |
| **加载 Foundation.dll** | ✅ LOAD_OK，`qt_plugin_instance=0x778c5fd0` | 探针 |

**结论**：Wine 环境已能加载屏幕笔全部核心 DLL，依赖齐全，插件入口可解析。可用于路线 A 的插件级验证。

## 四、验证探针说明（非功能代码）

- `probe_load.c` / `probe_load.exe`：32 位测试工具，仅做 `LoadLibrary` + `GetProcAddress`，**不执行任何绘图/钩子逻辑**，符合反重写条款（测试工具，非功能实现）。
- 位置：探针已复制到核心 DLL 目录 `extracted/app/HiteWPSHelper_V8.3.2.20210409/`，便于 DLL 依赖解析。

## 五、运行方式

```bash
cd <screenpen目录>
# 加载某个DLL
./wine_run.sh wine "$PWD/extracted/app/HiteWPSHelper_V8.3.2.20210409/probe_load.exe" Strokes.dll
# 运行任意Windows程序
./wine_run.sh wine <程序.exe> [参数]
```

## 六、已知限制与下一步

- Xvfb 的 `nodrv_CreateWindow` 警告在初始化时出现，但加载 DLL 不受影响；GUI 覆盖层需在 `:99` 显示下运行验证。
- Wine 9.0 对 Qt5.9.0 的图形渲染兼容性需在动态运行时进一步验证（画笔绘制、透明覆盖层）。
- **下一步**：编译一个最小 Qt 插件加载测试程序（调用 `qt_plugin_instance` 获取 `QObject`），验证能否从原 DLL 实例化 `StrokesPlugin` 对象——这将验证路线 A 的关键可行性。此步属于「调用层验证」，仍非功能重写。
