# TempObject — GitHub/Gitee 周更自动发布流水线（脱敏归档）

厦门一中综合素质评价系统（www.591iq.cn）的**周更自动发布工作流**：每周一 04:00 检测 GitHub `mc-lhz` 与 Gitee `mc_lhz` 的仓库变化，生成精美 HTML 富文本活动记录 + 定制信息图，自动发布到 591iq 写实记录。

本仓库是这条流水线的**代码与文档快照**，用于留档、复盘和迁移。所有凭据（密码、ssoToken、Cookie、PAT）均已剔除，仅保留结构说明与示例模板。

## 流水线总览

```
cron 0 4 * * 1（周一 04:00 Asia/Shanghai）
        │
        ▼
repo_monitor.py  ── 拉取两平台仓库/提交 ──► 变化键（push:/meta:/release:）
        │                    │
        │                    └─ 单平台失败 → partial 模式：失败方沿用上期基线
        ▼
变化去重（publish_history.json 中的键集合）→ 剔除历史已发布
        │
        ▼
diffs/ + diff_summarize.py → diff_summary_YYYYMMDD.json（结构化摘要）
        │
        ▼
图表：make_overview（2×2 仓库贡献概览）+ make_repo_card（变更长图）
        │
        ▼
定制信息图：手写 HTML → html_to_png.py（Chromium 渲染）→ PNG
        │
        ▼
正文：5000~10000 字精美 HTML 富文本（品牌色标题/对比表/引用块/强调条）
        │
        ▼
登录换 ssoToken → PublishActivity.py 发布 → 回执校验（本人/本校条数 +1）
        │
        ▼
repo_monitor.py --mark-published → 变化键落盘，避免下周重复发布
```

## 退出码

| 码 | 含义 | 处理 |
|---|---|---|
| 0 | 有新的未发布变化，产物已生成 | 继续做图与正文并发布 |
| 1 | 无变化 / 均已发布过 | 只汇总，不发布 |
| 2 | 两平台都拉取失败 | 不发布、不更新基线，脚本自动发告警邮件 |
| 3 | 图表或正文生成失败 | 汇报，脚本自动告警 |
| 6 | 发布期未预期异常（如上传超时） | 先查条数确认无半成品，再重试 |

## 目录结构

```
workflow/
  CONTRACT.md                  权威契约：发布口径、执行六步、登录与发布命令、历史演进表
  repo_monitor.py              主检测脚本（拉取/去重/diff/基线/告警/部分平台失败模式）
  diff_summarize.py            代码 diff 结构化摘要
  html_to_png.py               HTML → PNG（Chromium 无头渲染）
  token_cache.py               ssoToken 缓存读写
  publish_1221.py              发布驱动（放大上传超时 + 退避重试的封装）
  flow_chart.py / gen_flowchart.py / gen_flows_7d.py / info_card_template.py
                               早期流程图与信息卡生成实验
  recent7.py / recent_summary.py / _fix_charts_*.py
                               近 7 日汇总与固定报表重绘
  daily_run.log                运行日志（失败/成功留痕）
  infographics/                89 张定制信息图的 HTML 源码（change_YYYYMMDD_N.html）
  config.example.json          配置模板（真实 config.json 不入库）
skills/
  html/                        信息图与富文本页面的制作规范
  browser-use-automation/      浏览器自动化（备用登录资源需过人机验证时用）
  doubao-cron-scheduler/       定时任务管理
  doubao-visualization/        图表/图解呈现规范
```

## 关键设计取舍

1. **去重靠「变化键」而非日期**：`push:<平台>/<owner>/<repo>@<时间戳>`。同一提交被重复检出（网页档 `pushed_at` 漂移、旧提交回填）时，键相同即跳过。
2. **假阳性三条判据**：① 头部提交时间必须落在窗口内（`pushed_at` 会被回填刷新）；② 键时间与已发布键只差秒级且 head sha 未变 → 不是新变化；③ 网页降级档没有 `language` 字段，语言变空的 `meta:` 键属噪声。
3. **部分平台失败模式**：任一平台挂掉不再让整轮失败——成功方照常发布，失败方沿用上期 `snapshot.json` 条目（不误判仓库被删），并把 `partial={platform,error,stale_count}` 写进 `run_status.json`。
4. **配图顺序固定**：定制信息图 → 2×2 概览报表 → 变更长图。
5. **正文红线**：去标签 5,000~10,000 字；不得出现脚本/命令原文；凭据、口令、私钥路径一律不复述，只描述方法。

## 安全说明

- 本仓库**不含**任何真实凭据：`config.json`、`token_cache.json`、Cookie、`ssoToken` 均已排除（见 `.gitignore`），只保留 `config.example.json` 占位。
- 流水线涉及学校系统与未成年人信息，仅用于本人写实记录的自动化归档；不采集、不外传他人数据。
- 发布类脚本默认带 `--dry-run` 预览与 `--yes` 二次确认，避免误写。

## 迁移须知

`CONTRACT.md` 的「历史演进」表逐期记录了每轮的检出项、剔除理由、正文规模、记录 id 与踩坑结论（API 限流、网页降级档口径、登录方式变更等）。接手时先读那张表，能省掉大部分重复踩坑。
