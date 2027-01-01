#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GitHub 阻断对照实验：直连 vs 绕行

- 直连版：走系统 DNS。本机 github.com 被污染到 119.29.240.247，TLS 握手失败。
- 绕行版：复刻 Watt Toolkit 的核心手法：
    1) DoH(doh.pub) 拿干净 A 记录；
    2) 连接目标改为 IP —— urllib3 对纯 IP 不发送 SNI，等价于 WT 的「不发 SNI」；
    3) 手动保留 Host: github.com，让 HTTP 层 Host 正确；
    4) verify=False 忽略证书名不匹配（对应 WT 的 IgnoreSSLCertVerification）；
    5) 多个 DoH IP 逐个回退（对应 WT 的 ConnectCallback 多 IP 重试）。

三部分：
  Part A  HTTPS 主对照：直连 vs 绕行，循环到出现「直连失败 / 绕行成功」；
  Part B  直连失败细分：同一污染 IP 在三种校验策略下各自的失败表现；
  Part C  SSH(22) 端口对照：系统 DNS 污染 IP vs DoH 干净 IP 的 banner。
"""

import socket
import ssl
import threading
import time
import warnings

import requests
from urllib3.exceptions import InsecureRequestWarning

warnings.filterwarnings("ignore", category=InsecureRequestWarning)

TARGET = "github.com"
DOH_URL = "https://doh.pub/dns-query"
TIMEOUT = 8
MAX_ROUNDS = 12
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def system_ip(host: str) -> str:
    try:
        return socket.gethostbyname(host)
    except Exception as e:
        return f"解析失败:{e}"


# 沙箱注入了内部代理 CA（REQUESTS_CA_BUNDLE）与透明代理，会把污染 IP 的失败请求
# 暗中救活。两版统一 trust_env=False 剥离这层环境干扰，反映真实网络行为。
def _clean_session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False  # 不读代理环境变量、不用内部 CA bundle
    return s


def doh_a(host: str) -> list[str]:
    """用 DoH 绕过本地 DNS 污染，拿干净 A 记录。

    DoH 服务本身走沙箱内部通路（保留环境 CA），只负责返回干净的 IP 数据；
    其通路与下面 github.com 两版的对照无关。
    """
    r = requests.get(
        DOH_URL,
        params={"name": host, "type": "A"},
        headers={"accept": "application/dns-json"},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return [a["data"] for a in r.json().get("Answer", []) if a.get("type") == 1]


def direct() -> tuple[bool, str]:
    """直连版：系统 DNS（污染 IP）+ 标准证书校验。"""
    ip = system_ip(TARGET)
    t0 = time.time()
    try:
        r = _clean_session().get(
            f"https://{TARGET}/", headers={"User-Agent": UA}, timeout=TIMEOUT
        )
        ms = int((time.time() - t0) * 1000)
        return True, f"OK  status={r.status_code} len={len(r.content)} dns={ip} {ms}ms"
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        return False, f"FAIL dns={ip} {ms}ms {type(e).__name__}: {str(e)[:64]}"


def bypass(ips: list[str]) -> tuple[bool, str]:
    """绕行版：DoH 干净 IP + 连 IP(无 SNI) + Host 头 + 忽略证书 + 多 IP 回退。"""
    last = "无可用 IP"
    for ip in ips:
        t0 = time.time()
        try:
            # 连 IP：urllib3 对纯 IP 不发 SNI；Host 头手动保留原域名；
            # verify=False 忽略「连 IP 导致的证书名不匹配」。
            r = _clean_session().get(
                f"https://{ip}/",
                headers={"User-Agent": UA, "Host": TARGET},
                verify=False,
                timeout=TIMEOUT,
            )
            ms = int((time.time() - t0) * 1000)
            return True, f"OK  via={ip} status={r.status_code} len={len(r.content)} {ms}ms"
        except Exception as e:
            ms = int((time.time() - t0) * 1000)
            last = f"via={ip} {ms}ms {type(e).__name__}: {str(e)[:56]}"
    return False, "FAIL 所有 DoH IP 均失败 | " + last


def direct_variants(bad_ip: str) -> list[tuple[str, str]]:
    """Part B：同一污染 IP:443，三种校验策略下的失败表现。

    沙箱透明代理会「救活」带 SNI 且读内部 CA 的请求，因此这里刻意区分：
      a) 剥离环境 CA + 带 SNI  → 证书链校验失败（CERTIFICATE_VERIFY_FAILED）
      b) 忽略证书 + 不发 SNI   → TLS 握手超时（污染 IP 不完成握手）
      c) 读环境 CA + 带 SNI    → 被透明代理救活（假成功，对照组）
    """
    out = []

    # a) requests 剥离内部 CA（certifi 默认信任集）+ 标准 SNI
    t0 = time.time()
    try:
        r = _clean_session().get(
            f"https://{TARGET}/", headers={"User-Agent": UA}, timeout=TIMEOUT
        )
        msg = f"OK  status={r.status_code}（意外：未被阻断）"
    except Exception as e:
        msg = f"FAIL {type(e).__name__}: {str(e)[:52]}"
    out.append(("a. 默认信任集+SNI(证书校验)", f"{msg} {int((time.time()-t0)*1000)}ms"))

    # b) 原生 socket：CERT_NONE + 不发 SNI（server_hostname=None）
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    t0 = time.time()
    s = None
    try:
        s = socket.create_connection((bad_ip, 443), timeout=6)
        ctx.wrap_socket(s, server_hostname=None)
        msg = "OK（意外：握手成功）"
    except Exception as e:
        msg = f"FAIL {type(e).__name__}: {str(e)[:52]}"
    finally:
        if s:
            try:
                s.close()
            except Exception:
                pass
    out.append(("b. 忽略证书+不发SNI", f"{msg} {int((time.time()-t0)*1000)}ms"))

    # c) 读环境内部 CA + 带 SNI —— 透明代理会救活
    t0 = time.time()
    try:
        r = requests.get(f"https://{TARGET}/", headers={"User-Agent": UA}, timeout=TIMEOUT)
        msg = f"OK  status={r.status_code} len={len(r.content)}（被透明代理救活）"
    except Exception as e:
        msg = f"FAIL {type(e).__name__}: {str(e)[:52]}"
    out.append(("c. 环境CA+SNI(对照组)", f"{msg} {int((time.time()-t0)*1000)}ms"))

    return out


def ssh_banner(host: str, port: int = 22, timeout: int = 6) -> tuple[bool, str]:
    """建立 TCP 连接读取 SSH banner，模拟 git/SSH 是否可达。"""
    s = None
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.settimeout(timeout)
        banner = s.recv(128)
        return True, f"OK  {banner[:48]!r}"
    except Exception as e:
        return False, f"FAIL {type(e).__name__}: {str(e)[:48]}"
    finally:
        if s:
            try:
                s.close()
            except Exception:
                pass


def _relay_pipe(src: socket.socket, dst: socket.socket) -> None:
    """单向字节透传，直到一端关闭。"""
    try:
        while True:
            data = src.recv(4096)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def _relay_connection(client: socket.socket, target_ip: str, target_port: int) -> None:
    """单个连接：连上游 + 起两条透传线程（双向）。"""
    upstream = None
    try:
        upstream = socket.create_connection((target_ip, target_port), timeout=6)
        t_up = threading.Thread(target=_relay_pipe, args=(client, upstream), daemon=True)
        t_down = threading.Thread(target=_relay_pipe, args=(upstream, client), daemon=True)
        t_up.start()
        t_down.start()
        t_up.join(timeout=8)
        t_down.join(timeout=8)
    except Exception:
        pass
    finally:
        for s in (client, upstream):
            if s:
                try:
                    s.close()
                except OSError:
                    pass


def start_local_relay(target_ip: str, target_port: int = 22) -> tuple[int, threading.Event, threading.Thread]:
    """本地起 TCP 监听（0.0.0.0:随机端口），把流量透传到目标 IP:port。

    对应 WT：WinDivert 把 github.com:22 重定向到本地随机端口，
    TcpReverseProxyHandler 在该端口接客并连真实 github.com:22 纯字节透传。
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    port = listener.getsockname()[1]
    stop = threading.Event()

    def accept_loop():
        while not stop.is_set():
            try:
                client, _ = listener.accept()
            except OSError:
                break
            threading.Thread(
                target=_relay_connection, args=(client, target_ip, target_port), daemon=True
            ).start()

    th = threading.Thread(target=accept_loop, daemon=True)
    th.start()
    return port, stop, th


def part_a(clean: list[str]) -> None:
    print("=== Part A  HTTPS 主对照：直连 vs 绕行 ===")
    found = False
    for i in range(1, MAX_ROUNDS + 1):
        d_ok, d_msg = direct()
        b_ok, b_msg = bypass(clean)
        print(f"第{i:>2}轮 | 直连: {d_msg}")
        print(f"      | 绕行: {b_msg}")
        if not d_ok and b_ok:
            print("\n  >> 命中：直连失败 + 绕行成功")
            found = True
            break
        time.sleep(0.5)
    if not found:
        print(f"\n  >> {MAX_ROUNDS} 轮内未出现目标对照（阻断可能为间歇性或已恢复）")


def part_b(bad_ip: str) -> None:
    print("\n=== Part B  直连失败细分：同一污染 IP:443 的三种表现 ===")
    for label, msg in direct_variants(bad_ip):
        print(f"  {label:<26} {msg}")


def part_c(clean: list[str]) -> None:
    print("\n=== Part C  SSH(22) 完整链路对照（对应 WT 的 SshInterceptor + TCP 反代）===")
    bad_ip = system_ip(TARGET)

    # ① 直连：系统 DNS 污染 IP
    ok_bad, m_bad = ssh_banner(bad_ip)
    print(f"  ① 直连系统DNS污染IP  {bad_ip}:22          -> {m_bad}")

    if not clean:
        print("  (无 DoH 干净 IP，跳过反代链路)")
        return

    # ② 本地起 TCP 反代（模拟 WT：本地端口接客 → 连真实 github.com:22 透传）
    up_ip = clean[0]
    port, stop, th = start_local_relay(up_ip, 22)
    try:
        # ③ 客户端连本地反代端口读 banner
        ok_relay, m_relay = ssh_banner("127.0.0.1", port)
        print(f"  ② 本地反代 127.0.0.1:{port} → {up_ip}:22 -> {m_relay}")
        # ④ 旁证：干净 IP 直连本就能拿到 banner
        ok_clean, m_clean = ssh_banner(up_ip)
        print(f"  ③ 旁证-干净IP直连      {up_ip}:22          -> {m_clean}")

        if not ok_bad and ok_relay:
            print("\n  >> 命中完整链路对照：")
            print(f"     直连污染IP: {m_bad}")
            print(f"     本地反代:   {m_relay}")
            print("     客户端以为连的是 github.com:22，实际经本地端口被透传到真实 GitHub")
    finally:
        stop.set()
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            pass  # 唤醒 accept 循环退出
        th.join(timeout=2)


def main():
    print(f"[环境] 目标={TARGET}")
    bad_ip = system_ip(TARGET)
    clean = doh_a(TARGET)
    print(f"[环境] 系统 DNS 解析 = {bad_ip}")
    print(f"[环境] DoH 干净 IP   = {clean}\n")

    part_a(clean)
    part_b(bad_ip)
    part_c(clean)


if __name__ == "__main__":
    main()
