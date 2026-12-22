# RemoteConnecter 插件适配分析总结

## 分析对象

- 仓库：github.com/mc-lhz/RemoteConnecter（72 commits，0 star / 0 fork）
- 定位：学校电脑管理系统（内网远程控制软件），Python/Flask 多模块架构
- 分发方式：PyInstaller `-F` 单文件 exe + UPX 压缩，内嵌 Python 3.9，`--hide-console hide-early`（保 console 子系统以支持 ConPTY 终端）
- 服务端口：80（`app.run(host='0.0.0.0', port=80)`）
- 仓库结构：
  - `RemoteConnecter.py` — 主入口，Flask 应用 + 蓝图自动发现
  - `functions/` — 业务模块集合（main / screen / term / bilimusic / update / shared）
  - `build-product.cmd` / `build-develop.cmd` — 构建脚本
  - `bin/`（ffmpeg.exe）、`upx/`、`Installer/`（独立安装器子项目）

## 架构现状

1. **蓝图自动发现**：`discoverAndRegisterBlueprints()` 用 `pkgutil.iter_modules` 扫描 `functions/` 下所有 `*_bp` 模块，自动 `app.register_blueprint()`；含 `sock` 变量的模块在扫描完成后统一 `sock.init_app(app)`。
2. **打包约束**：`python39._pth` 限制 `sys.path` 且忽略 `PYTHONPATH`，导致 `--collect-submodules functions` 返回空列表，构建脚本必须逐个 `--hidden-import functions.xxx.xxx_bp` 显式罗列；运行时依赖 `pyi_rth_pkgutil` 钩子枚举 PYZ 内模块。
3. **资源定位**：模板/静态文件经 `--add-data` 打入 exe，`resourcePath()` 处理冻结态路径；`utils.py` 提供 `_MEI` 残留目录清理等工具。

## 插件适配结论

### 1. 不开新端口 ✅

`app.register_blueprint()` 仅在内存中修改 Flask URL 路由表，不涉及端口操作。插件蓝图与内置蓝图注册到同一 Flask 实例，统一在 80 端口监听。执行时序：

```
exe 启动 → discoverAndRegisterBlueprints(app)  ← 扫描 plugins/、加载插件、注册蓝图
        → app.run(host='0.0.0.0', port=80)    ← 所有路由（内置+插件）同端口服务
```

### 2. 打包后 exe 能动态运行 .py ✅

PyInstaller 冻结产物内部仍是完整 CPython 解释器。`importlib.util.spec_from_file_location()` 按显式文件路径加载模块，完全绕过 `_pth` 对 `sys.path` 的限制。插件内部 `import flask` 等依赖可正常解析（已存在于主进程 `sys.modules`）。

约束：
- 插件禁用相对导入（`from .shared import xxx` 会失败），须用绝对导入或自包含写法
- `_pth` 只影响 `import` 语句的搜索路径，不影响 importlib 显式路径加载

### 3. 加载时机 ⚠️

`discoverAndRegisterBlueprints()` 在 `app.run()` 之前只执行一次，插件必须启动前放好；运行时热加载需额外文件监听机制（如 watchdog）或管理端 API。

### 4. 插件可自带依赖库 ✅

推荐结构：

```
RemoteConnecter.exe
plugins/
    myplugin/
        myplugin_bp.py    ← 插件主文件
        lib/               ← 插件私有依赖（纯 Python 包 / .pyd）
```

加载机制：先 `sys.path.insert(0, plugins/myplugin/lib)`，再加载 `myplugin_bp.py`，插件内 `import xxx` 优先命中 `lib/`。

限制与缓解：
| 问题 | 影响 | 缓解 |
|------|------|------|
| 纯 Python 包 | ✅ 完全兼容 | 无需处理 |
| 编译包 (.pyd) | 须匹配 Python 3.9 + win_amd64 | `pip download --python-version 3.9 --platform win_amd64` |
| 版本冲突 | `sys.modules` 缓存优先，exe 已内置的库不可替换 | 插件库使用唯一命名空间 |
| 多插件共用同名库 | `sys.path` 先插入者优先 | 加载后不移除 sys.path 条目（支持延迟 import） |

### 5. 改造范围（最小化）✅

仅需修改 `RemoteConnecter.py`（约 30-40 行新增）：

1. `getPluginDir()` — 冻结态返回 `os.path.join(os.path.dirname(sys.executable), 'plugins')`，开发态返回项目根目录 `plugins/`
2. `loadPluginFile(filepath)` — `spec_from_file_location` + `module_from_spec` + `exec_module`
3. 扩展 `discoverAndRegisterBlueprints()` — 保留原 `functions/` 扫描，新增扫描 `plugins/` 下的 `*.py` 与目录插件，检查 `*_bp` Blueprint 变量并注册，检查 `sock` 并 `init_app`

`build-product.cmd` 与 `functions/` 各业务模块**无需改动**。

## 插件编写契约

```python
# plugins/myplugin/myplugin_bp.py
from flask import Blueprint

myplugin_bp = Blueprint('myplugin', __name__,
    template_folder='templates', static_folder='static')

@myplugin_bp.route('/myplugin')
def index():
    return 'hello from plugin'

# 可选：WebSocket（由 loader 自动 init_app）
# from flask_sock import Sock
# sock = Sock()
```

规范：
- 蓝图变量必须以 `_bp` 结尾
- WebSocket 变量固定命名 `sock`
- 禁止相对导入，依赖放插件同级 `lib/`

## 备选依赖注入方案

| 方案 | 原理 | 优缺点 |
|------|------|--------|
| 1. 预打包常用库 | `--collect-all` 打入 exe | 零用户感知，但体积增大、范围受限 |
| 2. `libs/` 目录（推荐） | exe 同级公共依赖目录 + `sys.path` | 加包免重打包，需管理 .pyd 版本兼容 |
| 3. 内置便携 Python + pip | 首次运行按 requirements 安装 | 最灵活，但体积大、首次启动慢 |
| 4. 插件自带 `lib/` | 每插件私有依赖隔离 | 隔离性最好，可能重复体积 |

推荐组合：**方案 1 + 方案 2**，插件自带 `lib/` 作为兜底。

## 最终可行性结论

**可行**。RemoteConnecter 的蓝图自动发现架构天然具备插件基因，改造量小（单文件 30-40 行），核心是 `importlib.util.spec_from_file_location` 绕过 PyInstaller `_pth` 限制；不开新端口、支持插件自带依赖、exe 免重打包即可扩充功能。
