# 交付索引（脱敏版）

## 文档
- 准入客户端分析
- 本地协议分析
- 协议报文样本库
- 认证联调分析
- 安装流程分析
- 安装分发整合
- 卸载链路分析
- 安全软件检测逻辑
- 规则引擎分析
- 设备指纹差异分析
- 产品风险清单
- 成果总汇

## 数据
- 协议报文样本：保留结构，敏感字段已占位化。
- 日志分析索引：保留统计结论，源码路径与组件名已移除。
- 反编译摘要：保留职责与调用关系，地址与偏移已移除。

## 服务端
- `server/mock_server.py`：协议研究占位实现。
- `server/install_server.py`：安装分发服务器。
- `server/downloads/README.md`：安装包目录说明。

## 脚本
- 协议研究与系统操作脚本：dry-run 桩。
- `scripts/prepare_install_distribution.py`：生成安装分发目录。
- `scripts/finalize_install_distribution.py`：生成 MD5 描述符。

## 保留常量
- 通用卸载码：`83d912c3cbb5c42b0fd8875d06d337d4`
