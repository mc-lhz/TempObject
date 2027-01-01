# 网络加速原理深度分析

分析基线：`BeyondDimension/SteamTools` `develop` @ `3cd87a579`（2026-12-13）。全部结论来自源码静态阅读，**未编译运行**；涉及协议效果处区分 `designed` 与 `verified`。

## 一句话本质

所谓"网络加速"并不是传统的游戏 UDP 加速器，而是**在本地跑一个可编程的 HTTPS 中间人代理（MITM）**：把目标域名的流量引到本地 → 用自签证书解密 → 按规则改写页面（注入脚本）或把请求转发到优选 IP → 再加密送回客户端。核心代码大量移植自开源项目 **FastGithub**（多个文件顶部注释标注出处 URL）。

## ① 把流量引到本地（四种模式，`ProxyMode`）

| 模式 | 手段 | 关键文件 |
|---|---|---|
| `DNSIntercept` | WinDivert 驱动抓 `udp:53` 包，命中加速域名就把 A/AAAA 记录伪造成 `127.0.0.1`／`::1`，手工交换 IP/UDP 源目的、改包长、重算校验和 | `DnsInterceptor.cs` |
| `Hosts` | 改 hosts 文件把域名指向本机 | `ProxyService.Operate.cs` |
| `System` | 设置系统 HTTP/HTTPS 代理为 `127.0.0.1:port` | 同上 |
| `PAC` | 下发按域名匹配的 `FindProxyForURL` 脚本 | `HttpProxyPacMiddleware.cs` |

## ② 解密（TLS 中间人，最精妙的部分）

- `TlsInvadeMiddleware` 预读连接前 2 字节，判断 `0x16 0x03`（TLS ClientHello）。**非 TLS** 连接会被塞一个 `FakeTlsConnectionFeature`，骗过 Kestrel 自带的 HTTPS 中间件让它跳过握手，`TlsRestore` 事后擦除——目的是在同一端口上共存明文与 TLS 流量。
- `UseTls` 的中间件顺序是 `TlsInvade → UseHttps → TlsRestore`。握手时按客户端 SNI 调 `CertService.GetOrCreateServerCert(domain)`，**用根证书现场签发叶子证书**；签发用 `Lazy<X509Certificate2>` + 锁去重，缓存 256 条、滑过期 30 分钟，Linux 用 `EphemeralKeySet`、Windows/macOS 需 PKCS#12 重导入。
- 未命中加速且无脚本的域名走 `TunnelPassThroughMiddleware` **纯 TCP 透传、根本不解密**。源码注释点明原因：自签证书无吊销信息，Windows 搜索／商店／Git 会因 `CRYPT_E_NO_REVOCATION_CHECK` 拒绝握手——这是很有工程经验的规避。

## ③ 转发与改写

- 入站连接管线（`KestrelServerOptionsExtensions.ListenHttpProxy`）顺序：`FlowAnalyze → HttpProxy → TunnelPassThrough → UseTls → Tunnel`。应用层管线（`YarpReverseProxyServiceImpl.Startup`）：`LocalRequest → Pac → RequestLogging → ReverseProxy → DisableRequestLogging`。
- **分发核心** `HttpReverseProxyMiddleware.InvokeAsync`：用 `DomainConfigMatcher`（2048 槽哈希缓存 + 路径正则动态规则）匹配域名 → 对未知域名做 DNS 污染检测（解析结果是 loopback 则回 500 并提示）→ 递归匹配子域配置 → `@domain`/`@uri` 占位符替换 → UA 改写 → 构造 `ScriptTransformer` 缓冲响应 → YARP `httpForwarder.SendAsync` 出站。
- **出站选路**（`ReverseProxyHttpClientHandler`）：`ConnectCallback` 按"配置 IP → ForwardDestination 解析 → 原域名解析"的顺序生成候选 IP，**逐个尝试 TCP、10s 超时、首个连通即用**——这是"优选 IP/测速选路"的落地。TLS 层用 `GetTlsSniPattern().WithDomain().WithRandom()` 构造自定义 SNI、连 IP 但按原始 host 校验 SAN（`ValidateServerCertificate` 容忍 name mismatch、要求其余错误为零）。支持 HTTP/3、二级代理（HTTP CONNECT／SOCKS4／SOCKS5 握手均有手写实现）。

## 脚本注入的细节

- `ScriptResponseBuffer` 只缓冲 `200 + text/html + 允许编码 + ≤4MB` 的响应，**超限立即转透传**——避免大响应吃满内存；且禁用同步 `Write`（防绕过缓冲打乱字节序）。
- `HandleScriptInject` 处理 `gzip/deflate/br`：先解压 → 找注入点 → 插入 `<script src="/WattToolkit_Inject/{id}.js">` → 重新压缩。**成功后主动移除 `Content-Security-Policy`、`ETag`、`Content-MD5`**，否则注入脚本会被 CSP 拦掉；失败则完整保留原响应（写入客户端后不可重发）。
- 脚本内容通过**同源路径** `/WattToolkit_Inject/{id}.js` 由 `HttpLocalRequestMiddleware` 本地供给，注释说明是为避免外域 script src 污染页面脚本的 publicPath。
- 注入点查找 `FindScriptInjectInsertPosition` 是手工倒序字节扫描 `</body>`/`</head>`，GitHub 域名另走"最后一个带 src 的 `<script>`"策略——纯字节级操作，无 HTML 解析依赖。

## 值得注意的设计与边界

- **进程隔离**：代理跑在独立子进程（`Program.cs` 的 `IPCSubProcessService`），主进程经 `dotnetCampus.Ipc` 的 `[IpcMethod]` 传配置、取流量统计（`MemoryPack` 序列化）和增量日志（`ProxyLogUpdate` 记录游标 + reset 标志）。
- **安全边界**：这套机制等价于系统级 HTTPS 中间人，依赖用户主动安装其根证书（`SetupRootCertificateWithResult`）。证书私钥、SNI 随机化、外部代理凭据都是敏感面。
- **待确认事项（已在 03 中核实两项）**：① `GetTlsSniPattern`/`WithRandom` 的实现位于子模块 `ref/Common`，03 已拉取并实证，对早期"随机 SNI"推断作了修正；② 证书信任安装、`DnsInterceptor` 的 WinDivert 改包均未在运行时验证；③ `TestSpeedAsync` 仍是 `NotImplementedException`——源码里没有真正的"测速"，选路只是"首个连通即用"。
