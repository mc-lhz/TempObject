# 服务端模块（脱敏版）

## 文件

| 文件 | 作用 |
|---|---|
| `mock_server.py` | 协议研究占位实现，不执行操作 |
| `install_server.py` | 安装分发服务器，提供 `/install` 与 `/download/*` |
| `downloads/README.md` | 安装包目录结构与生成方式 |
| `start_mock_server.ps1` / `stop_mock_server.ps1` | 占位脚本 |

## 安装分发服务器

```powershell
python server\install_server.py --host 127.0.0.1 --port 8080
```

- 默认只监听回环。
- 不记录请求体、账号、Token 或密码。
- 通过 `ASM_DOWNLOAD_ROOT` 指定下载根目录。
- 大体积二进制不提交 Git。

## 安全边界

- 所有地址、账号与密钥均为占位符。
- 安装模块可在隔离环境运行，但不包含真实目标信息。
- 协议研究脚本仍保持 dry-run 桩。
