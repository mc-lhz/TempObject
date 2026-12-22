# Cisco NAC Appliance（原 Cisco Clean Access）技术分析

> 本文依据 Cisco 公开文档整理，围绕 Cisco NAC Appliance 的体系结构、客户端发现协议、部署模式、策略模型与运维边界进行归纳。
> 文中不包含私有二进制补丁、凭据或真实环境地址。

---

## 1. 产品定位

Cisco NAC Appliance（Network Admission Control Appliance，早期称为 **Cisco Clean Access**）是一套网络准入与合规 enforcement 方案。其核心目标是在终端接入网络前，根据用户身份、设备安全状态和组织策略决定是否放行，并在必要时执行修复或隔离。

Cisco 官方将其描述为可由 **Clean Access Manager（CAM）** 统一管理，并通过 **Clean Access Server（CAS）** 与可选的 **Clean Access Agent** 执行的集成网络方案。相关概述见 [Cisco NAC Appliance Configuration Guide, Release 4.6(1)](https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/s_intro.html)。

### 1.1 主要组件

| 组件 | 职责 |
|---|---|
| **Clean Access Manager（CAM）** | Web 管理控制台，负责用户、角色、策略、CAS、Agent 安装包与升级管理 |
| **Clean Access Server（CAS）** | 网络准入执行点，负责发现、认证、 posture 检查、流量过滤与隔离 |
| **Clean Access Agent** | 可选终端代理，用于设备发现、凭据提交、安全状态检查与修复 |
| **Web Agent / Web Login** | 无需安装 Agent 的浏览器认证入口 |
| **CAM/CAS 管理通道** | CAM 与 CAS 之间同步运行参数、策略与状态 |

CAS 需要加入 CAM 的管理域后才能工作；官方文档明确指出，CAS 的绝大多数运行参数来自 CAM。参见 [Configuring the CAS Managed Network](https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/s_addSrvr.html)。

---

## 2. 部署模式

Cisco NAC Appliance 支持 **In-Band（带内）** 与 **Out-of-Band（带外）** 两类部署，并可在 L2 或 L3 环境中运行。

### 2.1 CAS 网关模式

| 模式 | 行为 |
|---|---|
| **Virtual Gateway** | CAS 作为网桥位于不可信网络与既有网关之间 |
| **Real-IP Gateway** | CAS 作为不可信网络的真实 IP 网关 |
| **NAT Gateway** | CAS 同时执行 NAT；官方指出该模式连接能力有限，通常不建议用于生产环境 |

### 2.2 In-Band 与 Out-of-Band

- **In-Band**：用户流量在认证与检查期间经过 CAS，放行后仍可能受 CAS 流量策略约束。
- **Out-of-Band**：认证与检查期间流量经过 CAS，通过后终端被转移到可信网络，后续流量不再经过 CAS。

L2 与 L3 的选择会影响 Agent 的发现方式、CAS 监听行为以及交换机/路由器的配置。L3 多跳部署需要显式启用 L3 support；L2 strict 与 L3 support 在官方文档中为互斥选项。

---

## 3. SWISS 发现协议

Cisco NAC Agent 使用 **SWISS** 这一专有会话发现协议寻找 CAS 并发起登录会话。

### 3.1 端口与方向

| 场景 | 端口 | 说明 |
|---|---|---|
| L2 发现 | **UDP 8905** | Agent 向本机默认网关发送发现报文，CAS 监听并响应 |
| L3 发现 | **UDP 8906** | Agent 向 CAM 的 Discovery Host 发送发现报文，CAS 拦截并响应 |

官方说明：Agent 通常每 **5 秒**执行一次 SWISS 发现；CAS 始终监听 UDP 8905/8906，但默认只接受 8905，启用 L3 support 后才接受 8906。详见 [Connecting to the CAS Using the SWISS Protocol](https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/s_addSrvr_ps6128_TSD_Products_Configuration_Guide_Chapter.html)。

### 3.2 Discovery Host

Discovery Host 默认取 CAM 的 IP 地址，用于 L3 发现。Agent 先尝试 L2 发现；若未找到 CAS，再向 Discovery Host 发送 L3 发现报文。该设计使 CAS 可以位于多跳网络之后，而不必与终端直接二层相邻。

---

## 4. CAM 与 CAS 通信

CAM 与 CAS 之间的部分管理通信使用 **Java RMI**，因此可能涉及动态分配端口。跨防火墙或 NAT 部署时，需要根据具体版本开放相应管理流量。Cisco 在硬件安装指南中专门列出 CAM/CAS 跨防火墙连通性要求，参见 [Cisco NAC Appliance Connectivity Across a Firewall](https://www3-realm.cisco.com/en/US/docs/security/nac/appliance/installation_guide/hardware/49x/hi_instal.html)。

运维要点：

- CAM 与 CAS 双向管理流量必须可达。
- NAT 场景需要按版本核对端口表。
- SSO、VPN 与高可用部署会引入额外端口需求。
- CAS 的 IP、证书、DNS 与时间配置变更通常需要 Update/Reboot 才能生效。

---

## 5. 策略与合规模型

Cisco NAC Appliance 的策略模型围绕以下对象展开：

1. **用户角色（User Role）**：决定认证方式、登录后权限、会话超时与可访问资源。
2. **设备要求（Requirements）**：定义防病毒、反间谍、补丁、注册表、服务、进程等合规条件。
3. **规则（Rules）**：将设备要求与检测结果组合成可执行判定。
4. **流量策略（Traffic Policy）**：按角色、子网、设备或时间控制网络访问。
5. **认证与修复**：未通过设备可被引导至修复页面、隔离 VLAN 或拒绝接入。

Cisco 3.6 版本发布说明还描述了 AV/AS 定义文件“允许落后当前日期若干天”的规则能力，说明合规判断不仅看“是否安装”，也看“定义文件是否足够新”。参见 [Release Notes for Cisco NAC Appliance, Version 3.6](https://www.cisco.com/en/US/docs/security/nac/appliance/release_notes/36/36rn.pdf)。

---

## 6. 典型接入流程

```text
终端接入不可信网络
        │
        ├─ Web Login：浏览器被重定向至 CAS 认证页
        │
        └─ Agent：SWISS L2/L3 发现 CAS
                    │
                    ▼
              用户身份认证
                    │
                    ▼
              设备 posture 检查
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
     通过                       未通过
        │                       │
        ▼                       ▼
  角色/流量策略放行         修复、隔离或拒绝
```

---

## 7. 版本与文档线索

Cisco 公开文档覆盖 3.6(x)、4.6(1)、4.9(x) 等版本。不同版本在 Agent 发现、L2/L3 strict、AV/AS 规则、SSO 与高可用方面存在差异，分析时应以对应版本文档为准。

| 文档 | 用途 |
|---|---|
| [Configuration Guide, Release 4.6(1)](https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/461cas-book.html) | CAS 部署、网络、SWISS、DHCP、SSO、本地认证与高可用 |
| [Clean Access Manager Guide, Release 3.6](https://www.cisco.com/c/dam/en/us/td/docs/security/nac/appliance/configuration_guide/36/cam36ug.pdf) | CAM 管理、用户角色、Agent 分发与策略配置 |
| [Release Notes, Version 3.6](https://www.cisco.com/en/US/docs/security/nac/appliance/release_notes/36/36rn.pdf) | 版本变化、AV/AS 规则与升级兼容性 |
| [Hardware Installation Guide, Release 4.9(x)](https://www3-realm.cisco.com/en/US/docs/security/nac/appliance/installation_guide/hardware/49x/hi_instal.html) | 硬件平台、CAM/CAS 跨防火墙与部署边界 |

---

## 8. 运维与排障要点

- **Agent 无法发现 CAS**：优先检查 UDP 8905/8906、默认网关、Discovery Host 与 L3 support。
- **CAS 已加入 CAM 但无法管理**：检查 CAM/CAS 双向 RMI 与管理端口、NAT 与证书。
- **认证后仍无网络**：检查用户角色、流量策略、VLAN 映射与 CAS 网关模式。
- **设备检查失败**：核对 AV/AS 定义日期、规则条件与修复策略。
- **配置不生效**：官方多处配置需要 Update 后 Reboot CAS 才生效。
- **跨版本升级**：参考对应 Release Notes 的 CAM/CAS/Agent 兼容矩阵。

---

## 9. 公开资料引用

1. Cisco, *Cisco NAC Appliance - Clean Access Server Installation and Configuration Guide, Release 4.6(1)*.  
   https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/461cas-book.html
2. Cisco, *Configuring the CAS Managed Network*（含 SWISS 协议说明）.  
   https://www.cisco.com/en/US/docs/security/nac/appliance/configuration_guide/461/cas/s_addSrvr_ps6128_TSD_Products_Configuration_Guide_Chapter.html
3. Cisco, *Clean Access Manager Installation and Configuration Guide, Release 3.6*.  
   https://www.cisco.com/c/dam/en/us/td/docs/security/nac/appliance/configuration_guide/36/cam36ug.pdf
4. Cisco, *Release Notes for Cisco NAC Appliance, Version 3.6*.  
   https://www.cisco.com/en/US/docs/security/nac/appliance/release_notes/36/36rn.pdf
5. Cisco, *Cisco NAC Appliance Hardware Installation Guide, Release 4.9(x)*.  
   https://www3-realm.cisco.com/en/US/docs/security/nac/appliance/installation_guide/hardware/49x/hi_instal.html

---

## 10. 结论

Cisco NAC Appliance 是一套以 **CAM 集中管理、CAS 网络执行、Agent 设备发现与 posture 检查** 为核心的准入体系。其最显著的协议特征是 Agent 通过 **SWISS over UDP 8905/8906** 发现 CAS；其最显著的部署特征是支持 **L2/L3、In-Band/Out-of-Band、Virtual/Real-IP/NAT Gateway** 多种模式。理解这些组件、端口与策略模型，是分析同类网络准入产品、设计实验环境和排查接入问题的基础。