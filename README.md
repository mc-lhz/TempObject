# Watt Toolkit（原 Steam++）网络加速原理与 GitHub 绕行机制分析

本分支归档对 `BeyondDimension/SteamTools`（现名 Watt Toolkit）源码的静态分析、子模块实证、云端配置实测，以及可复现的 Python `requests` 对照实验。

- 分析基线：`develop` 分支，提交 `3cd87a579`（2026-12-13）
- 已初始化核对的子模块：`ref/Common`、`ref/WTTS.MicroServices.ClientSDK`
- 云端配置实测：`https://api.steampp.net/accelerator/projectgroups`（HTTP 200）
- **措辞约定**：`designed` = 代码意图（静态阅读），`verified` = 有源码/配置/实测证据支撑；未验证项均显式标注。

## 文件清单

| 文件 | 内容 |
|---|---|
| `analysis/01-core-features.md` | 四个核心功能实现初析：网络加速、本地令牌、账号切换、库存游戏 |
| `analysis/02-accelerator-deep-dive.md` | 网络加速原理深度分析：引流、TLS 中间人、转发改写、脚本注入、进程隔离 |
| `analysis/03-github-bypass-mechanism.md` | GitHub 间歇性阻断绕行机制：SNI 真实实现、云端配置实测、"完全解决"命题批判 |
| `github_bypass_experiment.py` | 直连 vs 绕行对照实验脚本（三部分，实测均命中） |
| `experiment-results.md` | 对照实验实测输出与方法说明 |

## 核心结论

1. **本质**：所谓"网络加速"不是游戏 UDP 加速器，而是**本地可编程 HTTPS 中间人（MITM）+ 云端配置驱动的高概率绕行**，核心代码大量移植自 FastGithub。
2. **四层机制**：引流（WinDivert 伪造 DNS / Hosts / 系统代理 / PAC）→ 解密（自签证书 TLS 中间人）→ 转发改写（多 IP 候选逐个重试、不发/自定义 SNI、忽略证书校验、YARP/脚本注入）→ 协议特化（22/9418 端口重定向 + 本地 TCP 透传）。
3. **SNI 实证修正**：GitHub 规则 `FakeServerName` 大多为空 → **压根不发送 SNI**，而非早期推断的"发随机 SNI"。`@random`（`TickCount64`）存在但不用于 GitHub。
4. **域名覆盖实测**：云端配置 10 个分组，GitHub 主站 / raw / objects / API / Pages / Gist / Assets / Education / Uploads 全覆盖；但 12 条 GitHub 规则默认全部 `Checked=false`，需手动启用。
5. **对照实验 verified**：本机 `github.com` 系统 DNS 污染至 `119.29.240.247`；直连 443 证书校验失败 / 不发 SNI 握手超时、22 端口超时；DoH 干净 IP + 连 IP + Host 头 + 忽略证书拿到 200 首页，本地 TCP 反代拿到真实 SSH banner。
6. **"完全解决"不成立**：依赖手动勾选、管理员权限与 WinDivert 驱动、放弃证书校验、硬编码 IP 不过期；`TestSpeedAsync` 抛 `NotImplementedException`（连通≠快）；对全 IP 段封锁无能为力。是**高概率绕行**而非确定性解除。

## 复现

```bash
python3 github_bypass_experiment.py
```

脚本三部分：Part A HTTPS 主对照（循环至命中"直连失败 + 绕行成功"）、Part B 直连失败的三种表现、Part C SSH(22) 本地 TCP 反代完整链路。

## 注意

- 本分支不含 SteamTools 仓库源码、不含任何 API 令牌或账号凭证；云端配置中的 IP 为公开服务数据。
- 全部分析基于静态源码阅读与本机网络实测，未编译运行 Watt Toolkit 本体；WinDivert 改包、证书信任安装、实际连通成功率未验证。
