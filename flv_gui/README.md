# FLV 多线程接收器

HTTP-FLV 直播流接收与压测工具，带 Tkinter 图形界面。

## 功能

- 多线程同时接收同一个 FLV 地址，每线程独立连接
- 实时显示每线程速度、累计流量、视频/音频/总标签数、时间戳、分辨率与编码
- 支持自定义请求头（Cookie、Referer 等）、忽略 TLS 证书、自动重连
- 可选把收到的流保存为 .flv 文件
- 支持 http:// 和 https:// 的 HTTP-FLV 地址

## 运行

直接双击 `flv_gui.exe`，或携带地址启动：

```powershell
flv_gui.exe http://10.110.13.39:8085/live/1.flv
```

源码运行：

```powershell
pip install -r requirements.txt
python flv_gui.py http://10.110.13.39:8085/live/1.flv
```

## 参数说明

- 线程数：同时建立的接收连接数
- 时长：到时间自动停止，0 表示不限
- 错开：线程启动间隔，避免同一瞬间一起连接
- 超时：单次网络读取超时秒数
- 重连次数：连接中断后的重连上限，0 表示不重连
- 保存 FLV：按线程分别保存为 `T1_时间戳.flv`、`T2_时间戳.flv`
- 请求头：每行一个 `Name: Value`

请求头示例：

```text
Referer: http://10.110.13.39/
Cookie: JSESSIONID=xxxxxxxx
```

## 命令行

探测流信息：

```powershell
python flv_real.py probe http://127.0.0.1:8085/live/1.flv --duration 5
```

接收并保存：

```powershell
python flv_real.py client URL --duration 60 --output captures --name live.flv
```

带请求头：

```powershell
python flv_real.py probe URL --header "Referer: http://10.110.13.39/" --header "Cookie: a=b"
```

## 常见问题

- `10.110.13.39` 是内网地址，不在校园网或未连 VPN 时无法访问，播放器会一直 `connecting`
- 本工具只处理 HTTP-FLV，不支持 m3u8；HLS 请使用 HLS 版工具
- 保存的 FLV 可用 VLC、PotPlayer、ffplay 播放
- 若服务端要求登录，请从浏览器开发者工具复制 Cookie/Referer 填入请求头
