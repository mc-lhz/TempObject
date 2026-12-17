# SSH 连接笔记 — WPS 教育版 VM (192.168.142.129)

## 连接参数

| 项目 | 值 |
|------|-----|
| 主机 IP | 192.168.142.129 |
| SSH 端口 | 22 |
| 用户名 | admin |
| 密码 | 123456 |
| 私钥 | `~/.ssh/asm_vm` (ED25519) |
| 网络 | VMware VMnet8 (192.168.142.0/24) |

## 连接状态（当前 — 持续超时）

| 检查项 | 结果 | 说明 |
|--------|------|------|
| Ping | ✅ 成功 | <1ms，VM 可达 |
| TCP 端口 22 | ✅ 可连 | TCP 三次握手成功，有进程在监听 |
| SSH Banner | ❌ 超时（持续） | TCP 连接建立后 sshd 不返回 banner，已尝试 15s/30s/60s/120s 均超时 |
| 公钥认证 | ⚠️ 曾成功 | 第一次尝试得到 `Permission denied`，证明 sshd 曾正常响应 |
| 密码认证 | 未完成 | 因 banner 超时未能完成；密码：123456 |

**疑似原因**：WPS 放映占用 VM 系统资源，导致 sshd 无法及时响应 banner 交换；或 sshd 处于挂起状态。

**解决建议（需在 VM 内操作）**：
1. 重启 sshd 服务：`sudo systemctl restart ssh` 或 `sudo service sshd restart`
2. 临时停止 WPS 放映，释放系统资源后再连接
3. 检查 sshd 状态：`sudo systemctl status ssh` 或 `ps aux | grep ssh`
4. 检查防火墙：`sudo ufw status` 或 `sudo iptables -L -n | grep 22`

## 连接命令（SSH 恢复后执行）

### 方式 1：密码认证（推荐，用户提供了密码）

```powershell
# 方法 A：使用 ssh 交互式（会提示输入密码）
ssh -o ConnectTimeout=30 -o StrictHostKeyChecking=no admin@192.168.142.129

# 方法 B：使用 expect-like 自动输入密码
# PowerShell 示例：
$pw = "123456"
Start-Process -FilePath "ssh" -ArgumentList "-o ConnectTimeout=30 -o StrictHostKeyChecking=no admin@192.168.142.129" -NoNewWindow
# 在弹出窗口中手动输入密码 123456

# 方法 C：使用 PowerShell .NET Process 发送密码到 stdin
# 需要自行实现 expect 逻辑
```

### 方式 2：公钥认证（如果密钥匹配）

```powershell
ssh -i ~/.ssh/asm_vm -o ConnectTimeout=30 -o StrictHostKeyChecking=no admin@192.168.142.129
```

## 远程执行脚本

### 上传脚本到 VM

```powershell
# 方法 A：scp（密码认证，需交互式输入密码）
scp -o StrictHostKeyChecking=no remote_dynamic_analysis.ps1 enumerate_windows_enhanced.ps1 monitor_process.ps1 admin@192.168.142.129:~

# 方法 B：将脚本内容复制到远程 PowerShell
# 在 SSH 会话中：
#   cat > remote_dynamic_analysis.ps1 << 'EOF'
#   ...脚本内容...
#   EOF
```

### 在 VM 上执行动态分析

```powershell
# 进入 PowerShell
powershell

# 执行动态分析脚本
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force
./remote_dynamic_analysis.ps1

# 输出目录：~/wps_analysis/
```

### 下载分析结果

```powershell
# 从 VM 下载结果
scp -o StrictHostKeyChecking=no -r admin@192.168.142.129:~/wps_analysis/ ./wps_remote_output/
```

## 动态分析脚本内容（remote_dynamic_analysis.ps1）

脚本会采集以下信息：

1. **进程基线**：wpp/wps/et/Hite 相关进程、监听端口
2. **窗口枚举**：WPS 放映窗口类名/标题/HWND/进程名（替代 Spy++）
3. **HiteAddIn 监控**：是否运行、PID、模块、连接
4. **日志采集**：`C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt`
5. **注册表检查**：`HKLM\SOFTWARE\HiClass\HiteLightBoard` 等
6. **WPS 路径确认**：查找 wpp.exe 安装路径
7. **防火墙规则**：与 Hite/WPS 相关的规则
8. **全窗口详情**：所有可见窗口的 HWND/类名/标题/矩形

## 故障排除

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| SSH Banner 超时 | WPS 放映占用系统资源，ssd 响应缓慢 | 等待 WPS 放映结束，或降低 VM 负载后重试 |
| Permission denied | 公钥不匹配或用户名错误 | 使用密码认证（密码：123456） |
| 连接被拒绝 | SSH 服务未启动 | 检查 VM 内 sshd 服务状态 |

## 预期动态验证结果

安装 WPS 教育版后，应当能够观察到：

1. **wpp.exe 进程运行** - WPS 演示主进程
2. **放映窗口类名** - 静态推断为 `Hiteclass`，需 Spy++ 确认
3. **HiteAddIn.exe 常驻** - Qt 单实例，监听本地 socket
4. **日志写入** - `C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt`
5. **UDP 通信** - HHIPC.dll MyUdpSocket 在 127.0.0.1 上通信

---

*注：本笔记基于当前观察，SSH 连接状态可能随 WPS 放映负载变化。*