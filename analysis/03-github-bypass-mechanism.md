# GitHub 间歇性阻断绕行机制分析（含实证）

分析基线：`BeyondDimension/SteamTools` `develop` @ `3cd87a579`（2026-12-13），已初始化子模块 `ref/Common`、`ref/WTTS.MicroServices.ClientSDK`，并实测云端生产配置 `https://api.steampp.net/accelerator/projectgroups`。

## 结论先行

**"完全解决 GitHub 间歇性阻断"这个前提在源码层面站不住**。这套机制能覆盖绝大多数间歇性阻断场景，但有几处硬限制决定了它是"高概率绕行"而非"确定性解除"。

## 一、阻断成因与逐层对抗

| 成因 | 代码里的对抗手段 | 关键文件 |
|---|---|---|
| DNS 污染（域名被解析到坏 IP） | DoH 查询 + 本地 DNS 拦截改写 | `DnsDohAnalysisService`、`DnsInterceptor` |
| 部分 IP 段不通/路由抖动 | 多 IP 候选 + 逐个重试 | `ReverseProxyHttpClientHandler.ConnectCallback` |
| SNI 明文被 DPI 识别后 RST | 自定义/不发 SNI + 连 IP | `PrepareStreamAsync` |
| SSH/Git(22/9418) 端口阻断 | WinDivert 端口重定向 + 本地 TCP 反代 | `TcpInterceptor`、`GithubSsh/GitReverseProxyHandler` |

### 为什么对"间歇性"特别有效

1. **DNS 层**：加速域名经 DoH（`doh.pub` / dnspod）查询，绕开 UDP 53 污染；结果按 TTL 缓存、上限 9.9 分钟，且**空答案和失败不缓存**（下次重试）。`DNSIntercept` 模式下 WinDivert 把 `udp:53` 中命中加速域名的 A/AAAA 记录伪造成 `127.0.0.1`，把流量强行引到本地代理。
2. **连接层（最关键）**：`GetIPEndPointsAsync` 按"配置 IP → ForwardDestination 解析 → 原域名经 Dnspod 解析"产出候选 IP 序列；`ConnectCallback` 对每个 IP 建 TCP、10s 超时，**第一个连通就立即返回**，全失败才抛 `AggregateException`。阻断随机、局部，多候选 + 逐个重试使"总有一条路能通"成为高概率事件。
3. **SNI/证书层**：连的是 IP，但按 `GetTlsSniPattern()` 构造 SNI；证书校验容忍 name mismatch、按原始 host 校验 SAN，其余 `SslPolicyErrors` 一律拒绝（详见第三节实证修正）。
4. **传输层**：HTTP/3 探测作为 TCP 被阻断时的备选。只对无 body 的 GET/HEAD 且非强制 h3 的请求做 1s 窗口探测，失败则把 endpoint 塞进 `quicFallbackEndPoint` 交给 TCP 回退，并检查 `Alt-Svc` 防止连接池被系统 DNS 重新接管。
5. **非 HTTP 流量**：`git clone`（9418）和 SSH（22）不走 HTTP 代理，用 WinDivert 把 `loopback:22/9418` 的端口改写到本地随机监听端口（`GetAvailableTcpPort` 自动避让占用），本地 `TcpReverseProxyHandler` 再连真实 github.com——纯字节透传，不解密。

## 二、SNI 随机化的真实实现（verified）

读取 `ref/Common/src/BD.Common/Net/TlsSniPattern.cs` 与 SDK 的 `DomainConfig.cs` 后，**早期"发随机 SNI"的推断需要修正**：

- **默认 SNI 是原域名，不是随机值**。`GetTlsSniPattern()`：`TlsSni==false` → `None`；`TlsSniPattern` 为空 → `TlsSniPattern.Domain`（`@domain`）；只有 `TlsSniPattern` 是 `@random` 时才替换成随机数，且随机数用 `Environment.TickCount64.ToString()`（系统启动毫秒数，**非密码学随机**）。
- **SNI 完全由云端每条规则的 `FakeServerName` 字段驱动**：

| FakeServerName | 实际 SNI | 效果 |
|---|---|---|
| 空字符串 | `TlsSni==false` → **不发送 SNI** | 服务器回默认证书 → 靠 `IgnoreSSLCertVerification` 放行 |
| `@domain` / 具体域名 / `Github` | 用该值作 SNI | 伪装成别的域名 |
| `@random` | `TickCount64` 数字 | 每次连接变化的占位 SNI |

- **关键修正**：GitHub 规则里 `FakeServerName` 绝大多数是**空字符串**，意味着**压根不发 SNI**——这才是规避 SNI 阻断的实际手段（DPI 看不到 `github.com`），而非"发随机 SNI"。`@random` 确实存在（如 `ProxyType=4` 的 greasyfork 规则），但不用于 GitHub。

## 三、GitHub 域名覆盖（实测云端生产配置）

直接请求 `POST https://api.steampp.net/accelerator/projectgroups`（`-d '{}'`）返回 HTTP 200，10 个分组，含完整 `Github` 分组共 12 条规则：

| 规则 | 转发目标 | SNI | 默认勾选 |
|---|---|---|---|
| Github Dev | `20.43.185.14` | 空/不发 | 否 |
| Github Api | `githubapi.rmbgame.net` | 空/不发 | 否 |
| Github Assets | `githubdocs.rmbgame.net` | 空/不发 | 否 |
| Github Education | `educationgithub.rmbgame.net` | 空/不发 | 否 |
| Github Resources | `resources.github.com` | 空/不发 | 否 |
| Github Uploads | `uploads.github.com` | 空/不发 | 否 |
| Github Archiveprogram | `archiveprogram.github.com` | 空/不发 | 否 |
| Github UserContent | `23.235.37.133` | `Github` | 否 |
| Github Pipelines Download | `githubpipelines.rmbgame.net` | 空/不发 | 否 |
| Github 网站 (Git Push) | `20.207.73.82` | 空/不发 | 否 |
| Github App | `140.82.112.29` | 空/不发 | 否 |
| Github.io | `185.199.110.153` | 空/不发 | 否 |

**几处关键实证**：

1. **覆盖相当全**：主站、raw/objects/release 资源、API、Pages、Gist、Assets、Education、Uploads 都有独立规则——早期"新 CDN 域未覆盖"的担心在本次配置里基本不存在。
2. **但默认全部 `Checked=false`**：用户必须手动勾选启用；规则是"可用"而非"默认生效"。
3. **转发目标大量是硬编码 IP**（`20.207.73.82`、`23.235.37.133`、`140.82.112.29`、`185.199.110.153`）——这些 IP 需随 GitHub 基础设施调整由云端持续维护。
4. **`IgnoreSSLCertVerification=true` 几乎全开**：连 IP / 不发 SNI 必然导致证书名不匹配，只能整体放行证书校验——安全上等于放弃对这些连接的中间人防护。

## 四、硬编码 IP 与转发域名可达性实测

| 目标 | TCP:443 | TLS（不发 SNI） | 延迟 | 证书 |
|---|---|---|---|---|
| `20.207.73.82`（网站） | OK | OK | 5ms | `CN=github.com` |
| `140.82.112.29`（App） | OK | OK | 6ms | `CN=*.githubapp.com` |
| `185.199.110.153`（github.io） | OK | OK | 6ms | `CN=*.github.io` |
| `23.235.37.133`（UserContent） | OK | OK | 5ms | `CN=*.github.io` |
| `20.43.185.14`（Dev） | OK | OK | 6ms | `Kubernetes Fake Cert`（反代入口） |

4 个 `rmbgame.net` 自建反代全部可达；`resources/uploads/archiveprogram.github.com` 在当时解析到污染 IP `119.29.240.247`，TLS 超时。5/5 硬编码 IP 存活且证书正确，证明配置中的 IP 数据当前有效。

## 五、为什么"完全"不成立（关键限制）

1. **云端配置驱动、需手动启用**：`ProxyDomains` 来自 `IMicroServiceClient.Instance.Accelerate`，缓存 `LOCAL_ACCELERATE.json`；`Checked` 默认关闭。
2. **没有真正的测速**：`DomainResolver.TestSpeedAsync` 抛 `NotImplementedException`。选路只是"首个连通即用"，**连通 ≠ 快**。
3. **依赖强权限与平台**：`DnsInterceptor`/`TcpInterceptor` 全部在 `#if WINDOWS && !REMOVE_DNS_INTERCEPT` 下，需 WinDivert 驱动 + 管理员权限；macOS/Linux 只能用 System/PAC 模式。
4. **MITM 安全代价**：解密注入依赖安装根证书；`IgnoreSSLCertVerification` 放弃证书校验。
5. **对抗上限**：若封锁升级为全 IP 段阻断或深度行为识别，多 IP 重试和自定义 SNI 都会失效。

## 六、designed vs verified 汇总

- **verified（已验证）**：GitHub 域名覆盖完整（实测云端配置）；SNI 规避靠"不发 SNI + 忽略证书校验"而非随机化（源码实证）；硬编码 IP 当前存活（实测）；多 IP 回退、WinDivert 端口重定向、QUIC 备选机制均在源码中确认；DNS 污染与绕行有效性在本机对照实验中复现（见 `experiment-results.md`）。
- **未验证**：实际连通成功率（需多地区家庭宽带实测）；WinDivert 改包、证书信任安装未运行时验证；本仓库对照实验未编译运行 Watt Toolkit 本体。
- **结论**：这是**云端配置驱动 + 本地 MITM 转发**的高概率绕行方案，覆盖面和工程细节都到位，但源码无法支撑"完全解决"这一断言。
