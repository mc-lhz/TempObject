# 对照实验实测结果

脚本：`github_bypass_experiment.py`（Python 3.11 / requests 2.34.2 / urllib3 2.8.0）

## 方法说明

- **直连版**：走系统 DNS（`github.com` 被污染至 `119.29.240.247`）+ 标准证书校验。
- **绕行版**：复刻 Watt Toolkit 核心手法——
  1. DoH（`doh.pub`）拿干净 A 记录；
  2. 连接目标改为 IP（urllib3 对纯 IP 不发 SNI，等价于 WT 的"不发 SNI"）；
  3. 手动保留 `Host: github.com`；
  4. `verify=False` 忽略证书名不匹配（对应 `IgnoreSSLCertVerification`）；
  5. 多 IP 逐个回退（对应 `ConnectCallback` 多 IP 重试）。
- **环境干扰剥离**：沙箱注入了内部代理 CA（`REQUESTS_CA_BUNDLE`）与透明代理，会把污染 IP 的失败请求暗中"救活"成 200。两版统一 `trust_env=False` 剥离这层干扰；DoH 查询本身保留环境通路，只负责返回干净 IP 数据。
- **循环策略**：Part A 循环执行，命中"直连失败 + 绕行成功"即停止。

## 实测输出（2026-12-13，本机）

```
[环境] 目标=github.com
[环境] 系统 DNS 解析 = 119.29.240.247
[环境] DoH 干净 IP   = ['140.82.114.3']

=== Part A  HTTPS 主对照：直连 vs 绕行 ===
第 1轮 | 直连: FAIL dns=119.29.240.247 17ms SSLError: HTTPSConnectionPool(host='github.com', port=443): Max retries ex
      | 绕行: OK  via=140.82.114.3 status=200 len=540256 8493ms

  >> 命中：直连失败 + 绕行成功

=== Part B  直连失败细分：同一污染 IP:443 的三种表现 ===
  a. 默认信任集+SNI(证书校验)         FAIL SSLError: HTTPSConnectionPool(host='github.com', port=443): Ma 19ms
  b. 忽略证书+不发SNI              FAIL TimeoutError: _ssl.c:975: The handshake operation timed out 6005ms
  c. 环境CA+SNI(对照组)           OK  status=200 len=539993（被透明代理救活） 331ms

=== Part C  SSH(22) 完整链路对照（对应 WT 的 SshInterceptor + TCP 反代）===
  ① 直连系统DNS污染IP  119.29.240.247:22          -> FAIL TimeoutError: timed out
  ② 本地反代 127.0.0.1:44559 → 140.82.114.3:22 -> OK  b'SSH-2.0-9f29bbba\r\n'
  ③ 旁证-干净IP直连      140.82.114.3:22          -> OK  b'SSH-2.0-9f29bbba\r\n'

  >> 命中完整链路对照：
     直连污染IP: FAIL TimeoutError: timed out
     本地反代:   OK  b'SSH-2.0-9f29bbba\r\n'
     客户端以为连的是 github.com:22，实际经本地端口被透传到真实 GitHub
```

## 结论

| 环节 | 直连（污染 IP） | 绕行（DoH 干净 IP） | 对应 WT 机制 |
|---|---|---|---|
| HTTPS 443 | FAIL `SSLError` / 握手超时 | OK 200（真实 GitHub 首页 ≈54 万字节） | `DnsDohAnalysisService` + `ConnectCallback` + 不发 SNI + `IgnoreSSLCertVerification` |
| SSH 22 | FAIL 超时 | 本地反代拿到真实 `SSH-2.0-...` banner | `SshInterceptor` + `TcpReverseProxyHandler` |

**Part B 的意义**：厘清了"为何直连有时假成功"——沙箱透明代理会救活带 SNI 且读内部 CA 的请求，故主对照必须 `trust_env=False` 才成立；同一污染 IP 在剥离内部 CA 时表现为证书链校验失败，在不发 SNI 时表现为 TLS 握手超时。

## 诚实边界

- **verified**：DNS 污染对 443 与 22 均生效；`DoH → 连 IP → Host 头 → 忽略证书`链路对 HTTPS 有效；DoH 干净 IP 及本地 TCP 反代对 SSH 有效。
- **未复刻**：WT 的 TLS 现场签发（`CertService`）、脚本注入、WinDivert 驱动改包本身——本脚本是纯 Python 的"机制等价"对照；Part C 本地监听端口由脚本直接暴露给客户端，而非经 WinDivert 拦截 `github.com:22` 重定向。
- 单次本机测试，结果随网络环境、时间与地区变化；不代表多地区家庭宽带的实际成功率。
