# 天爱（tianai）滑块验证码端侧求解

门户 `xmyz.xmedu.cn` 的登录验证码已从图片型切换为 tianai 行为验证码（`captchaTypes.login = "behavior"`），旧 `/security/jcaptcha.jpg` + `j_captcha` 表单恒返回 `error=2`。本目录的 `tianai_login.py` 是不依赖任何历史 Cookie 的端侧求解实现。

## 链路

```
GET  /manager.html                        建会话（JSESSIONID）
POST /captcha/captcha!gen.action          取 cid + 背景图(600×360) + 模板图(110×360)
PIL                                       定位缺口横坐标
POST /captcha/captcha!check.action        换 captchaToken（code 200）
POST /j_spring_security_check             j_password=sha1(明文) + captchaToken
GET  /account/open-api/iqboard!login.action?service=CQES
     → 302 integrate.tianwayun.com → www.591iq.cn/#/mock_login?token=<32hex>
POST https://service.591iq.cn/account/loginBySSOToken
```

## 两个关键点

### ① 定位：轮廓梯度 + 内部色度双线索融合

缺口是「描了边、内部压灰」的拼图剪影，因此有两条互相独立的证据：

- **轮廓梯度**：模板 alpha 的外边界像素落在背景上的梯度均值，缺口处显著高于周围（描边/阴影）。
- **内部色度**：剪影内部 RGB 的 `max−min` 均值，缺口被去饱和后显著低于周围。

量纲不同不能直接相加，先各自 z-score 标准化：

```
Score(x) = z(梯度均值) − z(色度均值)
x* = argmax Score(x)
```

单一线索都会被随机色块背景骗到（实测用「全图最暗窗口」6 次全错），两条一起对上基本不会错。

### ② 提交：百分比判定，坐标系必须一致

服务端校验的是

```
movePercent = moveX / bgImageWidth  ≈  缺口位移 / 600    容差 0.02
```

原实现把 `bgImageWidth` 传成 600（原始宽），`moveX` 却是 318 宽容器下的缩放值，百分比只有真值一半 —— **定位再准也恒 `4001 基础校验失败`**。修法是两边同单位：要么都用原始 600，要么都用缩放后的 318（`bgImageWidth=318`、`templateImageWidth=58`）。

## 实测（2026-12-22）

| 方案 | 结果 |
|---|---|
| `crack_v6.py` 灰块漫水填充 | 2/32 ≈ 6% |
| 模板掩膜「暗洞对比」 | 0/6 |
| 全图最暗窗口 | 0/6 |
| 去 track `t` 字段（贴原始报文） | 0/5 |
| **双线索 z-score 融合 + 坐标系对齐** | **20/20 = 100%** |

整条登录链路 3/3 成功，单次 2.2~2.4 s，换出的 ssoToken `loginBySSOToken` 返回 `code 0`。

## 错误码

| 码 | 含义 |
|---|---|
| 200 | 校验通过，返回 `captchaToken` |
| 4000 | cid 已失效 / 已被 check 过 |
| 4001 | 基础校验失败——绝大多数是 `moveX / bgImageWidth` 不在容差内 |
| 50001 | 轨迹结构不完整 / 格式接近但被拒 |

## 已知边界

- 20/20 是当前样本与当前渲染样式下的结果；官方改样式（去描边、半透明、加纹理）需重新标定。
- 服务端是否额外校验轨迹（时序、加加速度、真人分布）取决于其配置；本实现只保证百分比与结构通过。
- 缺少 MAD 稳健标准化、边缘模板匹配与 top-k 候选校验，属可继续加固的方向。
