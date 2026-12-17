# Python 屏幕笔 —— 按 WPSHelper 原版侧栏 1:1 复刻

> 基于 Wine 实跑出的原版屏幕笔侧栏（`wine_原版屏幕笔侧栏_实跑截图.png`）重写。
> 在原有 Python 版基础上改造：**UI 按原版侧栏复刻、图标 100% 复用原版 PNG、压感逻辑保持原公式不变**。

## 一、复刻对象与布局

原版实跑：屏幕左右各一条白色圆角竖栏，贴边、垂直居中，尺寸约 **52 × 348 px**（1920×1080）。

| 位置 | 内容（自上而下） | 复刻实现 |
|---|---|---|
| 左右竖栏 1 | `<` **上一页** | `ID_TEACH_LASTPAGE.png` → PageUp |
| 左右竖栏 2 | `>` **下一页** | `ID_TEACH_NEXTPAGE.png` → PageDown |
| 左右侧栏 3 | 🖌 **批注** | `ID_ITEM_STROKE_BRUSH.png` → 画笔 |
| 左右竖栏 4 | 橡皮 **橡皮** | `ID_ITEM_DELETE_PIXEL.png`（真实擦除笔迹） |
| 左右竖栏 5 | 工具箱 **工具** | `ID_ITEM_TOOLBOX.png` → 弹出笔型面板 |
| 分隔线 | y≈281 的浅灰线 | — |
| 左右侧栏 6 | 门牌× **退出** | `ID_VISUALIZER_CLOSE.png` |

**样式直接复用（不是手写仿制）**：侧栏按钮的 QSS 模板、颜色 `#53627C`、字体族 `Microsoft YaHei`、选中态图片均从 `HHDocPlayer.dll` / 原版资源中**原样提取**，由 `ui/original_style.py` 加载并套用到真实 `QToolButton`；尺寸/位置/项距按 Wine 实跑截图测量（52×348、54 px 项距）。底板白底黑边圆角仍为代码绘制（原版底板为运行时绘制，无独立样式文件）。

> 「工具」面板收纳 11 种笔型、颜色、粗细、撤销、清屏、保存；侧栏本身与原版实跑截图一致，不额外堆按钮。

## 二、文件结构

```
screenpen_py/
├── main.py                    # 入口：创建画布 + 左右侧栏 + 工具面板并接线
├── ui/
│   ├── sidebar.py             # 【新增】原版双侧竖栏，按钮套用原版 DLL 提取的 QSS
│   └── original_style.py      # 【新增】从 HHDocPlayer.dll 提取的 QSS/常量加载器
│   ├── toolbar.py             【重写】「工具」弹出面板（11 笔型/颜色/粗细…）
│   └── canvas_window.py       # 全屏透明画布（已移除旧边缘翻页热区）
├── core/
│   ├── pressure.py            # Win8 Pointer 压感（未改动）
│   ├── pressure_win7.py       # Win7 RawInput 压感（未改动）
│   └── strokes.py             # 笔迹引擎（补橡皮擦除、压感半径统一）
├── resources/toolbar/*.png # 原版 6 侧栏图标 + 11 笔型图标，零重画
├── gui_verify_sidebar.py      # 1920x1080 GUI 实跑 + 截图
└── gui_verify.py              # 旧版笔迹渲染验证
```

## 三、功能对照

| 原版侧栏项 | Python 复刻实现 |
|---|---|
| 上一页 / 下一页 | 发送 `PageUp` / `PageDown`（Windows `keybd_event`，Linux `xdotool`） |
| 批注 | 切回画笔并高亮；可继续用「工具」面板选 11 种笔型 |
| 橡皮 | 真正擦除：按压感半径剔除笔迹点并拆分剩余笔画，可撤销 |
| 工具 | 弹出浅色圆角面板：11 笔型 / 颜色 / 粗细 / 撤销 / 清屏 / 保存 / 关闭 |
| 退出 | 结束程序 |

## 四、压感一致性（未改动核心公式）

| 环节 | 来源 | 实现 |
|---|---|---|
| Win8+ 采样 | `PressurePen.dll::processPenInfo`，`WM_POINTER*` + `GetPointerPenInfo` | `core/pressure.py` 保持不变 |
| Win7 采样 | `PressurePenWin7.dll::processPenInfoWin7`，`WM_INPUT`，VID=0x2621/PID=0x8411，压力 `raw/3`，坐标 `×1/32768` | `core/pressure_win7.py` 保持不变 |
| 压感→笔宽 | `HHStrokesVaryWidthTime::computePressure`：`width = minW + (1-p)*(maxW-minW)` | `pressure_to_width()` 原样保留 |
| 变宽轮廓 | `HHStrokesVaryWidthPressure`：半径 = 有效宽度 × 0.5 | `_radius()` 统一调用上式，避免两处公式漂移 |

三级降级：**Win8 Pointer → Win7 RawInput → 鼠标固定 p=0.5**。

## 五、运行

```bash
cd screenpen_py
python3.11 main.py --test              # 冒烟测试
python3.11 main.py                     # 启动（需 DISPLAY；Windows 即真实压感）
python3.11 gui_verify_sidebar.py       # Xvfb 下实跑并输出两张截图
```

## 六、实测结果

| 验证项 | 结果 |
|---|---|
| 11 笔型图标 + 6 侧栏图标 | ✅ 17 个原版 PNG 全部命中，零缺失 |
| 侧栏外观 | ✅ 与原版并排逐像素对比：52×348、垂直居中、白底黑边圆角、#53627C 图标文字、54px 项距、分隔线位置一致（见 `原版vs复刻_侧栏对比.png`） |
| 六按钮点击 | ✅ prev/next/annotate/eraser/tools/exit 全部命中并触发 |
| 翻页 | ✅ 实际发出 PageUp / PageDown |
| 橡皮 | ✅ 21 点 → 18 点，被擦除区段正确剔除 |
| 压感公式 | ✅ p=0 → 12.0，p=1 → 1.0（原版线性插值） |
| GUI 渲染 | ✅ `Python复刻_原版侧栏_实跑.png`、`Python复刻_工具面板_实跑.png` |

## 七、已知限制
- Linux/Xvfb 无压感硬件，压感降级为鼠标；真实压感需在 Windows + 鸿合压感笔上实测。
- Xvfb 无合成器时透明覆盖层抓图会变黑；验证脚本临时用白底模拟放映宿主，不影响 Windows 实际透明效果。
- 手势笔仅为方向箭头标注，未接入原版 `Gesture.dll` 识别模型。
