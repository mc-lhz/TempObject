# GitHub/Gitee 仓库每周总结 · 自动化契约

> 版本：v7（2026-10-08）· 本文件是定时任务执行契约的权威外置版。
> 定时任务 query 只保留核心意图与本文件引用；契约变更时更新本文件。

## 1. 任务概述

每周一 04:00（Asia/Shanghai，cron `0 4 * * 1`）检查 GitHub 用户 `mc-lhz` 与 Gitee 用户 `mc_lhz` 的仓库变化，
并检查邮件反馈系统 `feedback.mclhz.de5.net` 在线状态：

- **有新的未发布变化** → 登录 591iq 综合素质评价系统（www.591iq.cn）发布一条活动记录：
  正文 5000~10000 字（按内容量自适应）、精美 HTML 富文本排版（完整要点、逐仓库详细分析、
  提交信息与代码变更解读）；配图 = 按本次 diff 定制生成的 HTML 精美信息图（每变更仓库/功能一张）+
  2×2 仓库贡献概览报表 + 变更长图。
- **无新变化** → 只汇总不发布。

## 2. 发布契约（必须遵守）

### ① 发布前去重
脚本读取 `publish_history.json`（含此前每次已发布记录的变化键与正文），
只保留此前**未发布过**的新变化项；已发布过的变化不重复发布。

### ② 正文 HTML 富文本（无平台长度限制）
591iq 正文支持 HTML：`h3/p/b/i/u/font/ul/li/table/tr/td/th/blockquote/hr/code/pre/a`
及行内 `style`（color/text-align/background 等）均可正常渲染（2026-10-06 已实测）。
正文文字量 **5000~10000 字（标签另计），按本次内容量自适应**：
- 变化少（1~2 项小改动）→ 5000 字左右即可，不注水；
- 变化多（2+ 仓库大变更、多提交）→ 写到 8000~10000 字；
- 实测上限：10-06 已发布 2419 字长文；10-08 已发布 7093 去标签/17217 字符全文，均正常。
每条变化写清：仓库名、最新提交信息（含 sha 前缀）、变更文件数与增删行、功能要点与深度分析；
多条变化分段清晰。

### ③ 富文本美观要求（重要）
正文排版精美大气，参照 2026-10-06 已发布「自动化系统开发记录」精美版
（记录 ID `4837BB87FB2F429B936D0B7F623ECEF3`）风格：
- 品牌色标题（h3 深蓝/渐变或彩色）
- 彩色强调条 / 徽章标签
- 分组表格（table/tr/td/th + rowspan/colspan）
- 引用块（blockquote）、分隔线（hr）、加粗强调（b）、行内彩色 style
- **禁止**朴素列表堆砌或纯段落流水账；颜色协调、层次分明，观感像正式精致的电子刊物。

### ④ 固定行与状态行
- 正文末尾固定一行：「（完整流程与变更详情详见配图）」
- 该固定行之前保留脚本写入的反馈系统状态行：
  「反馈系统 feedback.mclhz.de5.net：在线/离线（原因）」，离线时特别提示。
- 禁止在正文里放脚本/命令原文，可放链接。

### ⑤ 配图构成与顺序（最终版）
1. **变更信息图**（AI 通读 diff 后自由设计定制 HTML 渲染，核心，每变更仓库/功能一张）→ 最前
2. **2×2 仓库贡献概览报表**（脚本生成：语言分布/近14天活跃/Star Top/概览，1920×1080）→ 居中
3. **变更长图**（脚本生成，自适应高度的仓库详情卡，含本次全部变更仓库的提交信息与文件清单）→ 最后

不再生成单独的语言饼图。

### ⑥ 深度代码分析以信息图形式呈现
- 脚本已把推送仓库代码 diff 落盘（`run_status.json` 的 `diff_files`），发布前必须通读 diff 生成定制信息图。
- diff 缺失（限流等）时生成「本次变更概述」信息图并标注「（代码 diff 暂缺）」。
- 提交信息/diff 抓取已内置网页降级档（Atom feed + commit .patch），一般不会再缺。

## 3. 执行步骤

### 步骤 1 · 运行监控脚本

```bash
python3 /home/user/Doubao/chats/38445446903551234/591iq_daily_monitor/repo_monitor.py
```

脚本内置能力：
- **GitHub 仓库列表四级降级**（防限流）：

| 档 | 方式 | 备注 |
|---|---|---|
| ① | 直连 `api.github.com` | 限流剩余 ≤15 分钟时自动等待到窗口重置后重试一次 |
| ② | 直连 `https://github.com/mc-lhz?tab=repositories` 网页 | 无 API 配额 |
| ③ | 镜像 API `https://MFYGSLTHNF2GQ5LCFZRW63I.mc-lhz.de5.net` | Base32(api.github.com).mc-lhz.de5.net |
| ④ | 镜像网页 `https://M5UXI2DVMIXGG33N.mc-lhz.de5.net` | |

- **提交信息与代码 diff 三级降级**：API → 镜像 API → 网页（Atom feed 取提交信息 + commit .patch 取 diff，无 API 配额）。
- Gitee 拉取、基线对比（snapshot.json）、发布契约去重（publish_history.json）。
- 生成 HTML 版正文骨架（build_summary 输出 h3/ul/li/p + 反馈系统状态行）。
- 邮件反馈系统健康检查（GET `https://feedback.mclhz.de5.net/` 首页，200 且含表单标记即在线；
  状态写入正文一行与 `run_status.feedback`）。
- 2×2 仓库贡献概览报表与变更长图生成。

**退出码含义：**

| 码 | 含义 | 处理 |
|---|---|---|
| 0 | 有新的未发布变化（已生成 run_status.json、record_body.txt、charts、diffs/，run_status 含 change_keys/diff_files/detail_items/charts/feedback） | 继续发布流程 |
| 1 | 无变化或变化均已发布过 | 无需发布 |
| 2 | 拉取失败 | 等 5 分钟重试一次，仍失败则直接汇报失败原因，不发布、不更新基线 |
| 3 | 固定图或正文生成失败 | 汇报错误，不发布 |

### 步骤 2 · 读取运行状态

读取 `run_status.json`：`record_title`（记录标题）、`body`（指向 record_body.txt）、
`charts`（overview/repo 图路径）、`change_keys`（待记录的变化键）、
`diff_files`（推送仓库的代码 diff 路径列表）、`detail_items`（明细项）、`feedback`（反馈系统状态）、
`diff_summaries`（结构化摘要 JSON 路径，若存在）。

登录凭据从 `config.json` 读取（student_id=学号、password=密码），**任何输出中不得泄露密码**。

### 步骤 3 · 变更信息图（核心，必须做）

**放弃固定模板与 graphviz 流程图**，为每个变更仓库/功能**自由设计**定制 HTML 信息图。

**3.1 先读结构化摘要（P0-2，AI 上下文瘦身）**：
- 脚本已自动生成摘要：repo_monitor.py 在有新变化时自动调用 diff_summarize.py，
  `run_status.json` 的 `diff_summaries` 字段即 `diff_summary_YYYYMMDD.json` 路径。
- 优先 Read 该文件：含每仓库提交列表（sha+subject）、文件清单（增删行）、hunk 头、
  变更行逐行摘录、关键符号、一行式 hint。
- 摘要不足以支撑信息图设计时，才回读 `diffs/*.diff` 原始文件对应段落（不必全量通读）。
- 摘要中「仅头部统计（无 patch 内容）」= Gitee API 不返回 patch 或二进制变更，如实标注。

**3.2 信息图设计**：
- 不做模板化排版，根据变更本质选择最贴切视觉：
  协议转换→左右对照；新增功能→步骤流程；重构→前后对比；修复→问题-方案-验证；多文件→两栏+图表。
- 可自定配色/布局/图表（HTML/CSS/SVG 均可）；文字必须 100% 精确对应 diff 内容
  （提交、文件、增删行、功能逻辑），**禁止编造**。
- 写法：完整 HTML 写到 `change_YYYYMMDD_N.html`（宽 1500 布局、深色或浅色科技风、中文标注、N 从 1 递增），
  渲染：`python3 html_to_png.py <html路径> -o change_YYYYMMDD_N.png`；
  渲染后必须 Read PNG 回读检查文字无乱码/截断，有问题修正重渲。
- diff 缺失时生成「本次变更概述」信息图并标注「（代码 diff 暂缺）」。
- 完成后把 PNG 路径列表写入 `run_status.json` 的 `flow_charts` 字段（改后回读确认）。
- 正文 `record_body.txt` 按契约②③用精美 HTML 排版写 5000~10000 字
  （脚本已给 h3/ul/li/p 骨架，在此基础上大幅丰富并套用品牌色标题、彩色强调条、表格、引用块；
  保持标签闭合、转义 `<>&`）；完整流程与逐文件明细以配图为准，正文不得当流水账。

### 步骤 4 · 登录 591iq（ssoToken 缓存复用）

1. 先 `python3 token_cache.py get`（读缓存 token 并调 loginBySSOToken 验证）
   - 退出 0 → 直接用其输出的 token，跳过验证码
   - 退出 1（无缓存或已失效）→ 走看图识别验证码路径
2. 看图识别验证码（技能根目录 `.user_skills/591iqautomatic`，先读 SKILL.md 与 tools/Access/VisionLogin.md）：

```bash
python3 tools/Access/VisionLogin.py new    # 取验证码图
python3 tools/Access/VisionLogin.py submit -u <学号> -p <密码> --state <state路径> --code <验证码>
```

   - 用读图能力识别「识图推荐」PNG 上的验证码（4~5 位小写字母与数字；看不清时可裁切放大首字符判断 i/l、0/o）
   - 退出码 2 = 验证码错误/过期 → 重新 new 换新图再试，最多 3 轮
   - 退出码 3 = 账号密码或网络错误 → 换验证码无用，直接汇报
3. 登录成功后 `python3 token_cache.py set <ssoToken>` 更新缓存（供下次复用）。
4. **登录备用资源（用户 2026-12-20 指定，勿删）**：`https://storage.to/ZJXG506N8`
   - 仅在「缓存 token 失效 + 看图登录连续失败/被拒」时启用；正常路径跑通就不要碰。
   - 该地址在命令行直取会被 Cloudflare 挑战拦（403 `cf-mitigated: challenge`），
     必须用浏览器（`computer_use_tool` / bu 平面）打开后人工确认再取用。
   - 取到的任何凭据只用于本轮登录，**不得写入正文、配图、日志、汇总，也不得回显**；
     登录成功后照常 `token_cache.py set` 更新缓存，并把结果只记「备用资源已启用，登录成功/失败」。
   - 内容性质未核（本轮仅登记未求值），下次启用前先自行判断是否仍适用。

### 步骤 5 · 发布活动记录

```bash
python3 tools/RecordCenter/PublishActivity.py --title "<record_title>" \
    --content-file record_body.txt \
    --image change_YYYYMMDD_1.png --image change_YYYYMMDD_2.png … \
    --image <charts.overview> --image <charts.repo> \
    --token <ssoToken> --yes
```

- 配图顺序：所有定制信息图在前 → 2×2 概览报表居中 → 变更长图最后。
- 成功标准：退出码 0 且回执一致（本人记录 +1、本校可见 +1、标题/正文/图片数核对一致）。
- 发布成功后：`python3 repo_monitor.py --mark-published`，把本次 change_keys 记入 publish_history.json（供下次去重）。
- 退出码 2（服务端拒绝）或 3（回执不一致）：记录错误详情并汇报，
  **不得重试发布，也不得执行 --mark-published**，以免产生重复记录。

### 步骤 6 · 汇总输出给用户

当日 GitHub/Gitee 两平台仓库数、变化项分类（新增/移除/推送更新/其他）与数量、
正文要点、每张定制信息图的设计思路与要点、邮件反馈系统状态（在线/离线，离线给出原因）、
是否已发布记录及记录标题；有被排除的已发布项时说明「已排除此前发布过的 N 项」；
无变化时明确说明「今日无变化，未发布」并附反馈系统状态。

## 3·补 运行日志与失败告警（P1-1）

- **运行日志**：脚本每次运行自动追加 `daily_run.log`（时间 / 退出码 / 备注：
  变化数、来源、diff 份数、反馈状态、mark-published 等）。排查历史运行直接看该文件。
- **失败自动告警**：退出码 2（拉取失败）与 3（图表/正文生成失败）时，
  脚本自动 POST 一条告警到反馈系统（→ 邮件 minecraft_lhz@163.com），标题含日期与原因。
- **发布失败告警入口**：发布环节（PublishActivity 退出码 2/3 等）失败时，
  AI 手动执行以下命令上报，便于次日复盘：
  ```bash
  python3 repo_monitor.py --alert "<【591iq每日监控】发布失败（YYYY-MM-DD）>" "<失败详情>"
  ```
  退出码：0=告警送达；6=告警发送失败。
- 无变化（退出码 1）与正常发布（0）不触发告警，只写日志。

## 4. 关键路径与文件

| 文件 | 作用 |
|---|---|
| `/home/user/Doubao/chats/38445446903551234/591iq_daily_monitor/` | 项目主目录 |
| `repo_monitor.py` | 主监控脚本（降级、去重、骨架、图表、日志告警、mark-published、--alert） |
| `diff_summarize.py` | diff 结构化摘要生成器（P0-2：提交/文件/hunk/符号 → diff_summary_YYYYMMDD.json） |
| `html_to_png.py` | HTML → PNG 渲染器（配图主路径） |
| `token_cache.py` | ssoToken 缓存 get/set |
| `run_status.json` | 单次运行状态（change_keys/diff_files/detail_items/charts/feedback/flow_charts/diff_summaries） |
| `record_body.txt` | HTML 正文（最终版） |
| `config.json` | 登录凭据（chmod 600，不外泄） |
| `snapshot.json` | 仓库基线快照 |
| `publish_history.json` | 已发布记录历史（去重依据） |
| `daily_run.log` | 每日运行日志（时间/退出码/备注） |
| `diffs/` | 每日代码 diff 落盘 |
| `diff_summary_YYYYMMDD.json` | 每日结构化摘要（AI 优先读） |

591iq 技能根目录：`/home/user/.doubao/agent_mode/workspace/.user_skills/591iqautomatic/`
（登录用 VisionLogin、发布用 PublishActivity、删除用 DeleteRecord、只读用 IqClient）。

## 5. 历史演进

| 日期 | 变更 |
|---|---|
| 10-03~04 | 系统搭建：监控脚本、基线、首条记录、每日 04:00 定时任务（cron `0 4 * * *`） |
| 10-04 | 近 7 日全量重跑；配图为 graphviz 流程图 + 2×2 概览 + 变更长图 |
| 10-05 | 首跑 API 限流根因修复（补提交/diff 网页降级档）；反馈系统接入每日工作流 |
| 10-05 下午 | 配图从 graphviz 演进为「AI 自由设计 HTML 渲染」（html_to_png.py） |
| 10-06 | HTML 富文本能力实测（2419 字长文）；正文契约从"精简"放宽到 500~1000 字；开发记录精美版 |
| 10-07 | 契约升级：正文 HTML 富文本 + 定制信息图核心流程 + token 缓存复用 |
| 10-08 | **契约上调至约 1 万字**（实测 7093 去标签/17217 字符发布成功）+ 富文本美观要求（契约③）；本文件外置为权威契约 |
| 10-08 晚 | **架构优化落地（v7）**：① cron query 瘦身、契约外置（P0-1）；② diff 结构化摘要 diff_summarize.py（P0-2）；③ 运行日志 daily_run.log + 失败自动告警 + --alert 入口（P1-1）；④ 正文 5000~10000 字按内容量自适应（P1-2） |
| 10-15 | **概览活跃 Top 与网页降级时间口径修复**：①「近14天活跃仓库Top」此前误取最旧 8 个仓库（act[-8:]），已修为最近推送的 act[:8]；② 网页降级档此前把仓库卡片 relative-time（实为 updated_at）当 pushed_at，已改为用户级活动 feed（mc-lhz.atom 的 PushEvent/CreateEvent/ReleaseEvent 事件时间=真实推送时间）补抓，feed 未覆盖的仓库以 updated_at 兜底并在图中加 * 标注；③ 仓库级 commits.atom 的 <updated> 是提交作者时间（如 cc2e487 提交于 09-30、10-13 才 push），不可作推送时间；④ norm_t 兼容 " UTC"/" GMT"/"±HHMM" 后缀；⑤ 基线 snapshot.json 已按修复后真实推送时间重同步（saved_at 2026-10-15T01:21:27+08:00），避免下次对比误报。已发布历史记录不受影响。 |
| 11-09 | **节奏改为周更**（`0 4 * * *` → `0 4 * * 1`，周一 04:00）：标题与 cron query 同步为「每周总结」，query 中层声明「周更周期内全部提交一并统计」；同时修掉门户 `system!currentTime.action` 404 导致的登录链中断（`serverTime()` 容错回退本地时间），该修复同步进 591iqautomatic 与按 README 新装的 AutoXMYZ 两个技能；本轮正文 9801 字 / 7 图，记录 id `A0B8EB24205041E6AF61D8DCDA560DDA` |
| 11-16 | **周更首个完整周期**：检出 2 项真实推送（AutoXMYZ `3470ba5` 描述去 591iq 品牌词 +1/−，mc-lhz.github.io `5bc751b` 首页双卡换位，2 文件 +9/−9）；正文 5934 字 / 4 图，记录 id `9D7F3C7B9EA5482F9BF591F82F6CB8F3`。新增实证结论：主页首卡指向的 `console` 路径在 Pages 上返回 404，且自定义 404 页会加载旧版化学配置（`huaxue_v3.21.7-beta`），属「改了一半未部署」，列为下周观察项。
| 11-23 | **本周变化最多的一期（9 项）**：新增 4 个仓库（XmyzVolunteerCredit / XMYZStudentVue / IntranetAccessManager / MikuSB，GitHub 45→49）、推送 4 项（RemoteConnecter `b7071b9` 凋亡/坏死双语义 + displaced/replayDone 双帧，6 文件 +300/−21；591iqAutomatic `914d6bf` 归档日期 10-25→11-08；bilimusic `e3c667e` 改名带版本 + 补 EOF 换行；Gitee TempFileTransfer `81f69e5` 新增 Erdős 1221 题清单 +23372）；正文 9153 字 / 6 图，记录 id `315257E70ACC4ACC9CB248559C3EA8A4`。新增判据：`meta:` 键须以 commits.atom 的 sha 反证，sha 未变即假阳性（本次 AutoXMYZ 依此排除 1 项）；Gitee 网页 stat 与 API files 口径可差（3 文件 +23421 vs 1 文件 +23372），以 API 为准并并列呈现。
| 11-30 | **周更第 3 期（8 项，其中 5 项动到代码/产物）**：RemoteConnecter 功能转正（`a1ca978` 3 文件 +87/−27：系统面板/文件管理从 `window.open` 新窗口改为内嵌 tab + 懒加载 + 返回/全屏，入口由文案判定改为 data-action）+ `a4faf08` v1.7.3（Release 说明仅「下周再补充」）；XMYZStudentVue `279cbee` 前端 mock 层（5 文件 +112/−5，axios adapter 覆盖两类实例，44 路由零错误）；XmyzVolunteerCredit `da1345b`+`612fd40` Wrangler/Vercel 双配置（8 文件 +1118/−5，文档自述「直接部署 API 会 500」）；IntranetAccessManager 0 提交但 3 个 Release（v0.1.1/v1.0「基于C#」/v1.1「转向Python」，2 分 23 秒内）；Py360 新增但为**空仓**；mc-lhz.github.io 三次提交把外链图标改成内联 SVG（净 +1/−1）；Gitee `ecdfce1` 新增 `wolfram-alpha-mirror.html`（8214 行/578KB/零外部依赖，由「闭形识别器」改名升级）。正文 7814 字 / 7 图，记录 id `51DEFACF713B4A908C3CF746DCA6EF36`。新增判据：`meta:`/`push:` 键的时间戳均需以 commits.atom 的 sha 反证（本次 AutoXMYZ 同提交第三次检出，sha 未变即排除）；概览报表饼图已改横向条形（语言高度集中时饼图小扇区标签压字），「今日变化」文案改「本次变化」以适配周更。
| 12-07 | **周更第 4 期（47 条报警 → 4 条真变化）**：上周走网页降级档（API 限流），本周 API 恢复后 `pushed_at` 口径切换，导致 41 条 push 里 38 条为时间戳漂移（head 提交早于窗口：QqDecrpt 2017-11-28、Eaglercraft-1.21.4-Sources 2025-11-11、WechatExporter 2025-02-26、Skills 2026-10-11），6 条 meta 为语言分类回填（其他 55 → 其他 20/Python 19/JS 11）。真变化 4 项：XmyzVolunteerCredit 8 次提交（merge `62ab39b` 19 文件 +516/−274：AsyncLocalStorage 请求上下文 + execBatch 统一 D1 batch/SQLite transaction + c.env 读取；`96925f4` custom_domain 报 100117 改 Worker Route；根目录 wrangler 同日加→删→装回，`.nvmrc`=22，线上 / 与 /health 均 200、/api/health 404）；RemoteConnecter 12-01 两次分支推送（`360f9fe` 6 文件 +243/−4 检查更新+nodepool、`c74b430` 1 文件 +4/−3 屏幕 auto 预设），提交写于 10-25，main 仍 a4faf08；XMYZStudentVue 补记 `279cbee`（7 文件 +520/−109：删源码 mockAdapter、改 scripts/inject 注入 __dev-auth.js，上期正文误把 15151b7 记在 279cbee 名下，本期勘误）；Gitee TempFileTransfer `8b8df4f` 新增 Relation-Explorer.html（6,246 行/246,933 字符/241 function/零依赖，区间算术+递归细分+Marching Squares；API 1 文件 +6246 vs 网页 3 文件 +8674）。正文 6,053 字 / 7 图，记录 id `6FF39B86C64C46CD9E5F6655FB9C424F`（58→59 / 54→55 / 323→324）。新增判据：①「键时间在窗口内」仍不够——分支推送会刷新 pushed_at 而主干不动，须再看落在哪个 ref、main head 是否变；②基线已改存 API 口径 pushed_at（snapshot 2026-12-07T04:08），若再退回网页档需重新容忍一次漂移；③变更长图须按「实际收录项」重生成（脚本默认把全部报警项都画进去，本期已用 make_repo_card 重画 4 项并裁掉底部空白）。
| 12-14 | **周更第 5 期（10 条报警 → 8 条真变化）**：API 仍限流（core=0，reset≈1797195050），退回网页降级档，与上周 API 口径 `pushed_at` 切换再造成 2 条时间戳假阳性（XmyzVolunteerCredit 仅差 1 秒 16:05:08 vs 16:05:07，head 仍 `6a300cc`；Eaglercraft-1.21.4-Sources 2025-11-11 旧日期、head `369de54` 未变，上期已发布）→ 剔除。真变化 8 项：①新增 5 仓（StudentMain 16 提交 +3,547/−80，四阶段复原教师端/学生端，0xC0000005 溯源至 offset 0x12ca0→VA 0x412CA0→sub_412C90 `mov cx,[eax]`、eax=NULL，根因为注册表 LanguageID 键缺失；LanClt `2e77e56` 37 文件 +2,596，13+2 个依赖 DLL 重写，破 0xC000007B/0xC0000139/RegOpen failed（KEY_ALL_ACCESS + WOW64 重定向 + 令牌降权），UDP 5030/5040/5300→5060、心跳 5000ms、结构体 0x18/0x2C、最小包 80B/上报 632B，原版面板弹出；WpsHelper `651b8d4` 31 文件 +4,925，HiteWPSHelper V8.3.3 静态只读→HiteWhiteBoard.exe 六模块 .NET4.0/x86，**仓库含明文口令与私钥路径笔记，正文/配图均不复述**；XMYZ `c652813`+`3075c07` 36 文件 +667/−136 Minecraft 世界存档；LocalExam 空仓 0 提交）；②推送 3 项（XMYZStudentVue `9e09ff8`+`14de7bc` 7 文件 +638/−621，漏引入 2 个 scoped CSS + 302 处 at-rule 左括号被 beautify 吞掉，修复后 CSS 1,166,846B / scopeId 11·20·1 / CSSOM 6,617 条 / 路由 34/34；XMYZStudent gh-pages `cd0a20f` 72 文件 +528/−528 补 at-rule 缺 `{`，76 个 CSS 解析错误 3→0；Gitee TempFileTransfer `e78f856`（说明仅「3」）1 文件 +3,721=chroma-studio.html，3,722 行/149,214 字符/129 函数，黑白上色七步流水线，依赖 unpkg onnxruntime-web + hf-mirror ddcolor-tiny）。正文去标签 7,456 字（平台计 17,229 字符）/ 8 图，记录 id `0C10C017F65D4BF9BD0890BB57104E1B`（59→60 / 55→56 / 324→325）。新增判据：④网页档 `stars/forks` 完全失真（报 2/0，实为 12/5），须以 ungh.cc + Gitee 校正；⑤网页档无 language 字段 → 语言分布须按上期校正分布 + 新增仓推定并在图上标注，不得冒充实测；⑥ungh.cc 可替代 GitHub API 取 createdAt/pushedAt（`https://ungh.cc/users/mc-lhz/repos`）；⑦默认分支可能是 master（StudentMain），`main.atom` 为 0 条是正常现象。 |
| 12-21 | **周更第 6 期（7 条报警 → 4 条真变化，全部 GitHub）**：首跑与 285s 重试均退出 2（Gitee 403 `Rate Limit Exceeded` → 继而 SSL 握手超时），据此把主流程改为**部分平台失败模式**：两平台都挂才 exit 2，只有一个挂则成功方照常发布、失败方沿用上期 snapshot 条目（不误判 removed），并在 `run_status.partial` 记录 `{platform, error, stale_count}`。第三跑 exit 0：7 项报警剔除 3 条（MikuSB 头部 `148446b` 提交时间早于窗口五周、属旧提交回填；XMYZStudentVue 与上期已发布键仅差 1 秒且 head 未变；XMYZStudent `meta:` 为网页档无 language 导致的语言字段置空），保留 4 项：XMYZ（4 提交 +24,146 行，`eb1aca3` 25 文件 +10,328 把思明校区做成数据驱动三维漫游：`index.html` 857 行/135,664B 单文件内联、three.js r160、`data/campus.json` 含 95 栋建筑/19 个 OSM 建筑/75 条道路/2,221 棵树、9 视点 16 标注、Playwright 35/35 通过 214.6s、影像源 ArcGIS World Imagery z19 人工判读 + OSM ODbL，页面自述仅供演示）；WpsHelper（5 提交 +89,000 余行，阶段 1 用五张 CSV 建索引 58,950 条导出/229 文件清单/85 个 PE，阶段 2–7 43 文件 +18,883 做假 `wpp.exe` 骗过 WpsMonitor、`FakeVstoServer` 回放 VSTO 帧、原 `HiteAddIn.exe` 双侧工具栏；**仓库内 `SSH_CONNECTION_NOTES.md` 含明文口令与私钥路径，正文与配图均只写「记录了口令与私钥路径」**）；StudentMain（3 提交含 2 次上期边界补记，Phase5 让 2016 版极域教师端识别自建学生端：发现层 UDP 4705/组播 224.50.50.42、媒体层 UDP 5512/组播 225.2.2.1、端口 5000+ChannelId×512，磁盘字节补丁 5 处 + 运行时补丁 3 处，崩溃 `0xC0000005 @ 0xCAD6D` 为 map 遍历与 LOGI 插入竞争，一键回归脚本十步 `RESULT=E2E_OK`）；LanClt（2 提交 +1,106/−72，屏幕共享从自建 UDP 5501/5502 + `SXR1` 头改为 LanCap32 原生 transport：`SetBroadcastAddress`→`SetScreenBroadcast`→`SX_SendScreen_Start`→原生回调→`SetScreenReceive`，Python 只注入 API；五坑：transport 第二参是回调槽、原生 socket 绑网卡 IP 打 127.0.0.1 会 `10049`、同机需 127.0.0.2/127.0.0.1 别名、学生端须关 ScreenX、`SetScreenReceive` 前要先设全局地址与窗口属性）。Gitee 9 仓接口全 403、提交页需登录，改以仓库主页 `Last Updated` 逐仓核对（全部 ≤ 12-13）判定本期无变化，基线原样保留。正文去标签 6,263 字（平台计 17,015 字符）/ 7 图（5 定制信息图 + 2×2 概览 + 变更长图），记录 id `A04109482E0B474696622E4B15EDC80E`（60→61 / 56→57 / 325→326）。**登录链路变更（重要）**：门户验证码已从图片型改为 tianai 行为验证码（`captchaTypes.login="behavior"`），旧 `/security/jcaptcha.jpg` + `j_captcha` 表单恒回 `error=2`，且 `error=2` 已无法区分「验证码错」与「凭据错」；本期改用用户提供的门户会话（`JSESSIONID` + 14 天 `remember-me`）走 `LoginToken.py jsessionid` 等价路径——**必须带 `Referer: /manager.html`**，否则 `iqboard!login.action` 仍 302→index.html→404；拿到 tianai 的 `captchaToken` 后 `j_spring_security_check` 才可能通过，或直接复用已登录会话。另：`/announcement/upload` 上传大图（≈1MB）在 60s 超时下会在第 4 张起 `SSL handshake timeout`（退出码 6、未产生记录），改 240s 超时 + 5 次退避重试后一次成功；发布前须先查条数确认无残留半成品记录再重试。 |
