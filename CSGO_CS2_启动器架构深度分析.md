# 7Launcher + RevEmu 启动器架构深度分析

> 分析对象：`dsh-acl-skill-809nvn.zip`（78 MB，186 个文件，含 201 MB 崩溃转储）
> 方法：静态 PE 解析、字符串取证、签名哈希比对、MINIDUMP 模块/内存还原、公开文档交叉核对
> 措辞约定：**「已验证」**＝有包内二进制/配置/转储直接证据；**「推断」**＝基于证据的机理判断，缺少运行时抓包或完整逆向确认

---

## 1. 结论摘要

这不是一个“纯离线启动器”，而是两套东西的叠加：

1. **7Launcher 1.7.3（SE7EN Solutions）**——Delphi 编写的第三方游戏分发/更新/皮肤管理前端（`Run_CS2.exe`），负责版本清单、aria2/BT 下载、补丁验签、皮肤包切换、服务器列表、配置写入。
2. **RevEmu（revCrew）**——Steam 客户端模拟器（`revLoader.exe` + `steamclient.dll` + `Steam.dll` + `rev.ini` + `*.signatures` + `platform/items_730.bin`），负责伪造 Steam 登录、SteamID、认证 Ticket、NSNet 服务与物品库存。

**离线化的本质是“去 Steam 客户端进程依赖”，不是“去网络依赖”。** 它把 `csgo.exe` 对 `steam.exe`/官方 `steamclient.dll` 的依赖替换为同目录的模拟 DLL 与本地共享内存，因此不需要登录 Steam 也能启动单机/本地对局；但 CS:GO 在连接服务器时仍存在 Valve Master Server、Steam 认证后端、Game Coordinator、SteamNetworkingSockets 等**真实网络调用**，完全断网时这些调用超时，于是报错；有网时请求得以完成，配合允许非官方客户端的服务器策略即可进入。

---

## 2. 身份判定与包结构

| 维度 | 已验证证据 |
|---|---|
| 启动器身份 | `Run_CS2.exe` 版本资源：`ProductName=7Launcher`、`FileVersion=1.7.3.0`、`Comments=7Launcher, Game Platform DRM-free`、`Copyright (c) 2026 SE7EN Solutions`；`Run_CS2.exe.old` 为 1.7.0.7 备份 |
| 模拟器身份 | `steamclient.dll` 导出 `Rev_BGetPlayerInfoBySteamID`、`Rev_Steam_BGetCallback`、`Steam_BLoggedOn`、`Steam_GSSendSteam2UserConnect`、`CreateInterface` 等 RevEmu 特征符号；含 `.themida` 与 `.boot` 节（Themida 加壳） |
| 运行日志 | `rev-client_730.log`：`Startup` / `RevEmu NSNet(UDP) Service started port 22015` / `Ticket: Rev Emu.` / `UserConnect IP = 127.0.0.1 \| SteamID = STEAM_0:0:404238301 (372)` |
| 实际安装路径（来自转储） | `G:\Game\Counter-Strike Global Offensive\` |
| 游戏版本 | `7lcfg_cs2.ini`：`[csgoClientVersion] BaseVersion=1.38.8.02`、`[cs2ClientVersion] BaseVersion=1.40.7.4`；`inf.ini` 服务器目标 `1.38.8.1 UP7` / `1.40.8.03` |

目录大致分四层：

```text
根目录/                     ← 7Launcher + RevEmu 控制面 + CS:GO stub
  Run_CS2.exe(.old)         7Launcher 主程序（当前/旧版）
  revLoader.exe             RevEmu 加载器
  steamclient.dll           RevEmu Steam3 模拟器
  Steam.dll                 Valve 原版 Steam2 引擎
  csgo.exe                  CS:GO 32 位入口（已打补丁）
  rev.ini / 7lcfg_cs2.ini / inf.ini / steam_emu.ini
  csgo.signatures / system.signatures / foreign.signatures
  rev-client_730.log / offline.html / installscript.vdf
  steam_appid.txt (=730) / stats.bin / socache.dt
  WebView2Loader.dll / chrome.pak
bin/                        ← Valve Source 引擎 32 位模块 + 原版 steam_api.dll
  engine.dll, launcher.dll, filesystem_stdio.dll, serverbrowser.dll,
  steamnetworkingsockets.dll, steam_api.dll, v8.dll, panorama.dll, ...
  v8_winxp/, locales/, map_publish/, prefabs/
7launcher/
  tools/aria2/aria2c.exe + aria2.conf
  logs/network-update.log
  csgo_icon.ico, cs2_icon.ico
csgo_20260726_...mdmp        ← 201 MB 崩溃转储（运行时证据）
```

> 注意：包内**不含** `csgo/bin/client.dll`、`client_panorama.dll`、`matchmaking.dll`、`server.dll`（`csgo.signatures` 中列出但文件缺失），也不含 `platform/items_730.bin` 与 `game/bin/win64/`（CS2 64 位侧）。这是从完整安装目录抽取的“核心控制面 + 引擎公共层”切片，不是可直接运行的完整游戏。

---

## 3. 架构分层与启动链路

```mermaid
flowchart TD
  A["Run_CS2.exe (7Launcher 1.7.3)<br/>Delphi + WebView2 + WinHTTP/Indy"] -->|"读 inf.ini / 7lcfg_cs2.ini"| B["版本清单 & 4 镜像<br/>up.se7en.ws / up.7launcher.com<br/>up.7launcher.ru / updater.se7enkills.net"]
  A -->|"aria2 JSON-RPC 127.0.0.1:port/jsonrpc"| C["aria2c.exe<br/>HTTP + BT/DHT 分包下载"]
  B -->|"torrent/lzma + SHA256/公钥验签"| D["DepotInstaller.exe apply --patch<br/>Se7enService.exe"]
  A -->|"写 rev.ini / 7lcfg_cs2.ini<br/>写 SteamClientDll 环境变量与注册表"| E["revLoader.exe (38 KB)"]
  E -->|"Local\SteamStart_SharedMemFile<br/>Local\SteamStart_SharedMemLock<br/>SteamChrome_MasterStream_spid%u_mem-IPCWrapper"| F["CreateProcessA: csgo.exe -steam -silent"]
  F -->|"LoadLibrary / 注入"| G["steamclient.dll (RevEmu, Themida)<br/>CreateInterface → SteamClient020 等"]
  G -->|"调用 / 转发 Steam2 接口"| H["Steam.dll (Valve 原版 Steam2 引擎)"]
  F -->|"加载引擎"| I["bin/launcher.dll → bin/engine.dll"]
  I --> J["bin/steam_api.dll (Valve 原版)"]
  I --> K["bin/steamnetworkingsockets.dll<br/>bin/serverbrowser.dll"]
  G -->|"伪造 SteamID / Ticket / 库存<br/>NSNet UDP+TCP 22015"| I
  G -->|"读取本地库存"| L["platform/items_730.bin<br/>皮肤包由启动器下载更新"]
  K -->|"真实 UDP 27011"| M["Valve Master Server<br/>208.64.200.52:27011"]
  K -->|"真实网络"| N["游戏服务器 / Valve 认证后端"]
```

**启动时序（已验证部分）**

1. `Run_CS2.exe` 读取 `inf.ini`、`7lcfg_cs2.ini`、`rev.ini`，把玩家名（`GamePlayerName=admin`）、战队标签（`GameClanTag=s7k`）、等级（`GameRankLevel=18`、`GamePrivatRank=40`）、头像开关（`GameUseAvatar=True`）同步到 `rev.ini` 的 `[steamclient]` 段——这两个文件中的键值一一对应，且 `Run_CS2.exe` 字符串里能同时看到 `GameClanTag`/`ClanTag`、`GameRankLevel`/`RankLevel` 等双套键名。
2. `Run_CS2.exe` 调用 `revLoader.exe`；CS:GO 路径由 `inf.ini [naz2] run=\revLoader.exe` 指定，CS2 路径为 `inf.ini [naz1] run=\game\bin\win64\revLoader.exe`。
3. `revLoader.exe` 解析 `rev.ini [Loader] ProcName=csgo.exe -steam -silent`，建立 Steam 风格的共享内存与事件对象，设置环境变量/注册表 `SteamClientDll=steamclient.dll`、`SteamAppId`/`SteamGameId`（`steam_appid.txt` 为 730，引擎侧 `bin/steam_appid.txt` 为 745），创建进程并以 `LoadLibraryA`/`GetProcAddress` 完成挂钩，随后由模拟 DLL 接管 Steam 接口。
4. `csgo.exe` 加载 `bin/launcher.dll` → `bin/engine.dll`；引擎通过 `CreateInterface` 请求 `SteamClient020`、`SteamUser022`、`SteamMatchMakingServers002` 等接口（这些版本字符串在 `bin/engine.dll` 中可直接读到），由 `steamclient.dll` 提供。
5. `rev-client_730.log` 记录模拟器启动 NSNet 服务、生成 LobbyID、签发 `Ticket: Rev Emu.`、分配 `STEAM_0:0:404238301`。

---

## 4. 各二进制作用逐一解析

| 二进制 | 大小 | 身份 / 版本 | 作用与关键证据 |
|---|---|---|---|
| `Run_CS2.exe` | 6.34 MB | 7Launcher 1.7.3.0，Delphi（VCL/Indy/WebView2） | 主控制面：更新镜像切换、aria2 引导、`7Launcher-SourceMetadata/1` 元数据、`DepotInstaller.exe " apply --patch "`、`SE7ENPATCH_TRUSTED_PUBLIC_KEY_HEX` 验签、皮肤包选择、头像安装（`\platform\avatar.dat`）、服务器浏览器、`http://127.0.0.1:%d/jsonrpc`（aria2 RPC） |
| `Run_CS2.exe.old` | 7.66 MB | 7Launcher 1.7.0.7 | 旧版备份，资源节 0x288800 → 新版本 0xc7400（本地化/UI 资源扩充） |
| `revLoader.exe` | 38 KB | RevEmu 加载器（PDB: `D:\VS\RevLoader 1\Release\revLoader.pdb`） | 导入 `CreateProcessA`、`MapViewOfFile`、`CreateFileMappingA`、`SetEnvironmentVariableA`、`GetPrivateProfileStringA`、`RegSetValueExA`；字符串含 `Local\SteamStart_SharedMemFile`、`SteamChrome_MasterStream_spid%u_mem-IPCWrapper`、`SteamClientDll`、`Software\Valve\Steam\ActiveProcess`、`DRMStart unable to CreateFileMapping`；负责启动进程并注入模拟 DLL |
| `steamclient.dll` | 7.01 MB（虚拟 39 MB） | RevEmu Steam3 模拟器，Themida 加壳；伪装 `FileVersion=23.2.10.0` | 导出 `CreateInterface`、`Steam_BLoggedOn`、`Steam_GSBLoggedOn`、`Steam_GSSendSteam2UserConnect`、`Rev_Steam_BGetCallback`、`Rev_BGetPlayerInfoBySteamID` 等；伪造 SteamID/Ticket/库存/好友/NSNet；崩溃转储证实其从游戏根目录加载（`0x5cdb0000`） |
| `Steam.dll` | 389 KB | Valve 原版 Steam2 引擎（2000–2003，`Source Control ID 248965`） | 175 个 Steam2 风格导出（`SteamCheckAppOwnership`、`SteamLogOn`、`SteamEnumerateApp` 等），提供 Steam2 协议与 UserID Validation（参考 RevEmu 配置注释：`SteamDll` 用于支持真实 SteamID 校验） |
| `csgo.exe` | 1.16 MB | CS:GO 32 位启动 stub（时间戳 `0x5dfc26fc`） | **被修改**：SHA1 实测 `23CC5208…`，而 `csgo.signatures` 记录为 `4E48FF45…`；导入 `WriteProcessMemory`/`VirtualProtect`/`VirtualAllocEx`/`FlushInstructionCache`/`CreateMutexA` 等 Steam stub + 自修改常用 API。缺少原版参照，无法定位具体补丁字节 |
| `bin/steam_api.dll` | 263 KB | Valve 原版 Steam API `06.82.00.51`（1057 导出） | SHA1 `EA86E4BD…` 与 `csgo.signatures` **完全一致**，未被篡改 |
| `bin/engine.dll` 等 66 个 | 合计 ~70 MB | Valve Source 引擎组件 | 除 `csgo.exe` 外，包内全部 66 个签名清单条目的 SHA1 与 `csgo.signatures` **完全一致**（CRC 字段为字节序反转的 CRC32，等价一致）；硬编码 `207.173.177.12:27013`、`67.132.200.140:27013`、`http://steamcommunity.com` |
| `bin/steamnetworkingsockets.dll` | 3.40 MB | Valve SNS/SDR 网络库 | 硬编码 `https://api.steampowered.com`、`https://api.steamchina.com`、`https://partner.steam-api.com`、`https://api.beta.steampowered.com` |
| `bin/serverbrowser.dll` | 1.03 MB | Valve 服务器浏览器 | 含 `s.steamcommunity.com`；负责向 Master Server 查询服务器列表 |
| `7launcher/tools/aria2/aria2c.exe` | 6.02 MB | aria2 下载器 | `split=64`、`bt-enable-lpd=true`、`dht-entry-point`、`peer-id-prefix=-7LAR-`；配合 `--enable-rpc=true --rpc-listen-all=false --rpc-listen-port=...` 由启动器通过本地 JSON-RPC 控制 |
| `WebView2Loader.dll` | 124 KB | MS Edge WebView2 加载器 | 启动器内嵌 UI（`TCustomEdgeBrowser`、离线提示页 `offline.html`） |
| `csgo.signatures` / `system.signatures` / `foreign.signatures` | 7.0 / 1.5 / 1.0 KB | RevEmu 完整性签名库 | 每条 `路径~SHA1:...;CRC:...` + 聚合 `DIGEST:`、`AUTH:`；用于核对二进制版本是否被改动/是否与模拟器补丁匹配 |
| `chrome.pak` + `bin/locales/*.pak` | 2.5 MB + 60 个 | Chromium/CEF 资源 | Panorama UI 与多语言本地化 |
| `installscript.vdf` | 473 B | Valve 安装脚本 | 写 `HKLM\software\valve\cs2\installpath` |

**崩溃转储（`csgo_20260726_003032_1_x32E2ADD8_accessviolation.mdmp`）的运行时佐证**

- 195 个已加载模块；主模块 `G:\Game\Counter-Strike Global Offensive\csgo.exe` 位于 `0x00530000`。
- `steamclient.dll` 位于 `0x5cdb0000`（大小 `0x25a9000`），**来自游戏根目录**，系统中未加载 `Steam\steamclient.dll`；同时加载 `Steam.dll` 的 Steam2 路径未出现于模块表，说明 `SteamClient=True` 时主要由 `steamclient.dll` 承担模拟。
- 已加载 `csgo\bin\client.dll`（`0x36800000`）、`server.dll`（`0x3bd10000`）、`matchmaking.dll`（`0x77db0000`）。
- 异常：`0xc0000005`（访问违例），`ExceptionAddress=0x3bf5ff96`，落在 `server.dll` 地址区间内（读空指针）。
- 进程内存 UTF-16 字符串中出现 `csgo.exe -steam -silent`、`steam_api_c.dll`、`Steamclient.dll`、`Local\cs_SkinPreviewsInit`、`Local\cs_skin`。
- 结论：模拟器确实在游戏进程内生效，且皮肤预览/共享内存机制在运行时被使用。

---

## 5. CS:GO / CS2 离线化如何实现

归纳为四根支柱：

### 5.1 替换 Steam 客户端层
- 不启动 `steam.exe`；`Run_CS2.exe` 字符串明确提示 `"The running process steam.exe is detected, it is recommended to close the Steam."`。
- 用 `steamclient.dll`（RevEmu）实现引擎所需的 `CreateInterface` 与 `ISteam*` 接口，用 `Steam.dll`（原版 Steam2）补 Steam2 接口，用 `bin/steam_api.dll`（原版）处理程序侧 API 调用。
- `rev.ini` 的 `SteamClient=True`、`SteamUser=SteamPlayer` 与 `Run_CS2.exe` 对 `[steamclient]` 段 `PlayerName/ClanTag/RankLevel/PrivatRank/Use_avatar` 的写入，构成“假账号身份”。

### 5.2 加载器注入与 IPC 模拟
- `revLoader.exe` 建立 `Local\SteamStart_SharedMemFile`、`Local\SteamStart_SharedMemLock`、`SteamChrome_MasterStream_spid%u_mem-IPCWrapper`，模拟 Steam 与游戏之间的共享内存 IPC；设置 `SteamClientDll`/`SteamAppId`/`SteamOverlayGameId` 环境变量与 `HKCU\Software\Valve\Steam\ActiveProcess` 注册表项。
- 启动 `csgo.exe -steam -silent`（CS2 为 `cs2.exe -steam -silent -insecure`，`-insecure` 显式禁用 VAC）。
- `csgo.exe` 的 SHA1 与签名文件不符 → 入口 stub 经过修改，配合模拟 DLL 完成去 Steam 校验（具体补丁内容未验证）。

### 5.3 NSNet 与本地服务
- `rev.ini [GameServerNSNet] EnableNSNetSvc=BOTH`，日志显示 UDP/TCP 22015 双协议启动，LobbyID 与 `Ticket: Rev Emu.` 由本地签发，`UserConnect IP = 127.0.0.1`。
- 这是 RevEmu 为 CS:GO/TF2/Dota2 提供的 NSNet 模拟服务，用于本地/私服连接层的握手；`[GameServer]` 的 `AllowOldRev`/`AllowUnknown`/`AllowOldRev74` 等策略对应公开 rev.ini 文档中“服务器决定是否接受模拟器客户端”的开关。

### 5.4 版本清单、补丁验签与双版本并行
- `inf.ini` 通过 `[naz1]`（CS2，`appname=cs2`）、`[naz2]`（CS:GO Legacy，`appname=csgo`）描述两条产品线，各自有 `adr`、`run`、`adrskach1`（`https://fdl.pm/c/cs2/core` / `https://fdl.pm/c/csgo/core`）、`ver1` 与 `RevEmuItemsVersion=53`。
- 更新走 4 个镜像 + `.torrent` + aria2（BT/DHT/分包），补丁由 `DepotInstaller.exe` 执行，带 `SE7ENPATCH_TRUSTED_PUBLIC_KEY_HEX` 公钥验签、SHA256 与 size 校验；`Se7enService.exe`/`Se7enServiceManager.exe` 作为本地服务处理受保护文件替换。
- `csgo.signatures` 等三份签名文件用于 RevEmu 侧的文件完整性/版本匹配校验。

---

## 6. 皮肤 / 物品解锁机制

**核心是替换本地库存数据库 `platform/items_730.bin`，而非修改官方服务器数据。**

已验证证据链：

1. `Run_CS2.exe` 字符串：
   - `items_730.bin.lzma`、`items_730.bin_stattrack.lzma`、`items_730.bin_allstickers.lzma`、`items_730.bin_empty.lzma`
   - `platform\items_730.bin`、`platform\items_730.bin.lzma`、`RevEmuItemsVersion`
   - `https://se7en.ws/csgo-skins-update`、`Clear skins cache`、`Select Skins Pack`、`7Launcher Standard`、`No skins (Fast game launch)`
   - `7lcfg_cs2.ini` 中 `SkinPackType=0`，`inf.ini` 中 `revemuitemsversion=53`
2. `7launcher/logs/network-update.log` 记录过 `https://updater.se7enkills.net/cs2/addfiles/platform/items_730.bin.lzma` 的 404，直接证明该文件是从 `addfiles/platform/` 在线拉取的皮肤包资源。
3. 公开资料交叉核对：`platform/items_730.bin` 是 RevEmu 的库存文件，可用 RevEmuInventory 编辑器读取/写入皮肤编号（paintkit）、模板编号（pattern）、磨损（float）、StatTrak、贴纸、手套、音乐盒等字段；7Launcher 的皮肤包预设即对应不同变体（标准 / 标准+暗金 / 全贴纸 / 空库存 / 自定义）。
4. 运行时：`steamclient.dll` 通过模拟的 Steam Inventory / Game Coordinator 接口把 `items_730.bin` 中的物品提供给客户端；转储内存中的 `Local\cs_SkinPreviewsInit`、`Local\cs_skin` 与崩溃转储文件名中的 `SkinPreviews` 说明存在本地预览缓存（对应启动器“Clear skins cache”功能）。

**边界（推断，但与证据一致）**：这些物品只存在于客户端本地会话，不写入 Valve 库存；在启用 VAC/官方匹配的服务器上无法通过模拟器登录，因此不会把皮肤“带进”官方对局。供皮肤预览的 `chrome.pak`/WebView2 与 `bin/locales/*.pak` 只负责 UI 展示。

> 说明：以上为对既有二进制的技术原理分析，不构成对绕过付费/DRM 的操作指引。

---

## 7. 为什么无网进服务器报错、有网就可以

### 7.1 根因一句话

**RevEmu 只模拟了本机 Steam API 层，没有模拟 Valve 的远端网络服务；而 CS:GO 连接服务器是一条“Master Server 拉列表 → Steam/GC 认证握手 → 目标服务器连接”的链路，其中多个环节仍会真实访问 Valve 的 IP/域名。断网时这些出站请求失败或超时，触发引擎报错；有网时请求能到达，配合允许非官方客户端的服务器策略即可进入。**

### 7.2 已验证的真实网络依赖（包内硬编码）

| 组件 | 端点 | 用途 |
|---|---|---|
| `rev.ini [steamclient]` | `MasterServer=208.64.200.52:27011` | Valve HL2/CS:S/CS:GO Master Server（UDP 27011），服务器浏览器拉取服务器列表。公开 rev.ini 注释也明确这是 Valve masterserver |
| `bin/engine.dll` | `207.173.177.12:27013`、`67.132.200.140:27013` | Valve 旧版认证/连接端点 |
| `bin/steamnetworkingsockets.dll` | `https://api.steampowered.com`、`https://api.steamchina.com`、`https://partner.steam-api.com` | Steamworks Web API / SDR 中继配置 |
| `bin/serverbrowser.dll` | `s.steamcommunity.com` | 社区/好友服务器相关查询 |
| `run_cs2` 更新面 | `up.se7en.ws` 等 4 镜像、`fdl.pm` | 启动器自身更新、皮肤包、核心文件（与进服务器报错无关，但同样需要网络） |

`network-update.log` 中大量 `code=12002`（`ERROR_INTERNET_TIMEOUT`）正是 WinHTTP 连接 `https://up.se7en.ws/cs2/inf.ini` 超时，证明该环境网络本身不稳定/受限。

### 7.3 分层因果链（已验证事实 + 推断）

```text
[本地] csgo.exe + steamclient.dll(RevEmu)
        ├─ 伪造 SteamID / Ticket: Rev Emu.           ← 已验证（日志）
        ├─ NSNet UDP/TCP 22015                       ← 已验证（日志）
        └─ 加载 items_730.bin 皮肤库存                ← 已验证（字符串/公开资料）
              │
              ▼ 需要外网的部分
[远端] 1) Master Server 208.64.200.52:27011 拉服务器列表   ← 已验证（配置）
       2) Steam/GC 认证握手、Ticket 校验、SNS/SDR 中继      ← 推断（引擎/SNS 端点 + 公开 rev.ini 策略文档）
       3) 目标游戏服务器侧的访问策略                        ← 推断（rev.ini [GameServer] Allow* 策略）
```

- **无网时**：(1) 服务器列表无法获取，Internet 标签为空或超时；(2) 引擎启动/连接服务器时的 Steam 后端握手（`Steam_BConnected`/`Steam_BLoggedOn`、`SteamServersConnected_t`、GCSDK 的 `CGCClient`、`SteamNetworkingSockets` 的 SDR 连接）无法完成，客户端报出 Steam 连接丢失/验证失败/无法连接服务器一类错误。因为模拟器返回的“已登录”是本地状态，但底层网络调用没有被拦截或本地 stub 化。
- **有网时**：这些请求能够到达 Valve 端点（即使返回拒绝或空响应，也不会卡死在超时），随后连接进入服务器侧校验环节。RevEmu 的公开 `rev.ini` 文档显示服务器有 `AllowOldRev`、`AllowUnknown`、`AllowCracked`、`AllowLegit` 等策略，并且历史上“STEAM validation rejected / client dropped by server”正对应服务器拒绝非 Steam/模拟器客户端。因此只有**服务端允许 RevEmu/Unknown 客户端**的私服才能连入；官方 VAC 服务器不会放行。
- **为什么单机/本地对局不需要网**：本地离线模式、人机、局域网自建服务器不依赖 Valve Master Server 与 Steam 认证后端，本地 `127.0.0.1` 的 NSNet + RevEmu Ticket 即可闭环，这也是 7Launcher 宣传“离线模式仍可开启本地对局”的原因。

### 7.4 可验证判据（如需进一步确认）

1. 断网抓包/NetStat 观察 `csgo.exe` 对 `208.64.200.52:27011`、`207.173.177.12:27013` 与 `api.steampowered.com` 的 SYN/UDP 请求及超时。
2. 对比 `rev.ini` 中 `MasterServer` 指向不可达地址与指向可达地址时的报错文案差异。
3. 用 `-insecure` 连接一台明确允许 No-Steam/RevEmu 的私服，与连接官方 VAC 服务器对比，可区分“客户端网络依赖”与“服务器策略拒绝”两类错误。

---

## 8. 证据可信度与未决事项

| 结论 | 等级 | 说明 |
|---|---|---|
| 7Launcher 1.7.3 + RevEmu 双组件身份 | 已验证 | 版本资源、导出表、日志、配置多重印证 |
| 66 个 bin 模块哈希与签名清单一致；`csgo.exe` 不一致 | 已验证 | 逐文件 SHA1/CRC32 比对 |
| `revLoader` 注入与共享内存机制 | 已验证 | 导入表 + 字符串 |
| 皮肤依赖 `platform/items_730.bin` 及多变体包 | 已验证（文件名/配置/日志）+ 公开资料补充 | 包内无该文件本身，无法验证其二进制格式 |
| `csgo.exe` 具体补丁字节/绕过点 | **未验证** | 缺少原版 csgo.exe 参照，未做反汇编差分 |
| `steamclient.dll` 内部实现细节 | **未验证** | Themida 加壳，静态字符串不可读 |
| 无网报错中每一步 Valve 后端校验的精确顺序 | **推断** | 基于硬编码端点、公开 rev.ini 文档与引擎接口；未抓包、未动态调试 |
| CS2 侧 64 位 `revLoader.exe` 与 `items_730.bin` 实际结构 | **未验证** | 对应目录不在本 zip 内 |

---

## 9. 风险与合规提示

该组合属于第三方非官方客户端：替换 `steamclient.dll`、伪造 SteamID/Ticket、启用 `-insecure`、修改本地库存数据库，均违反 Steam 订阅者协议与游戏服务条款，可能触发 VAC 封禁或账号/法律风险；`steamclient.dll` 使用 Themida 加壳且由非官方渠道分发，存在供应链安全风险。本报告仅作架构与网络依赖的技术分析，不建议用于规避正版授权或接入在线服务。
