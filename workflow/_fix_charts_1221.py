#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-21 两张固定图重绘（审校后 4 项真变化 + 口径修正）。

相对脚本默认版的三处修正：
1. 语言分布：尾部聚合桶改名「其余合计」（默认会再生成一个与已有「其他」重名的条）；
   并在图内标注「※ GitHub 网页档 16 仓未取到 language，计入『其他』」。
2. 概览：本次变化 4 项，并标注 Gitee 本期 API 403 未取到、基线沿用、下期补记。
3. 变更长图：只画审校保留的 4 项（脚本默认把 7 条报警全画，含 3 条假阳性）。
"""
import datetime
import json
import os
import importlib.util

BASE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rm", os.path.join(BASE, "repo_monitor.py"))
rm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rm)

snap = json.load(open(os.path.join(BASE, "snapshot.json"), encoding="utf-8"))
merged = list(snap["repos"].values())
TODAY = "2026-12-21"

plt = rm._setup_plot_font()
fmt_short = rm.fmt_short
C = ["#2F80ED", "#27AE60", "#F2994A", "#EB5757", "#56CCF2",
     "#9B51E0", "#6FCF97", "#F2C94C", "#828282"]

fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.2), dpi=150, constrained_layout=True)

# —— 左上：语言分布 ——
lang = {}
for r in merged:
    l = (r.get("language") or "其他")
    lang[l] = lang.get(l, 0) + 1
items = sorted(lang.items(), key=lambda x: -x[1])
if len(items) > 8:
    head, tail = items[:8], items[8:]
    merged_bucket = ("其余合计（%s）" % "、".join(k for k, _ in tail), sum(v for _, v in tail))
    items = head + [merged_bucket]
ax = axes[0][0]
lv = [v for _, v in items]
ln = [k for k, _ in items]
ly = list(range(len(items)))[::-1]
ax.barh(ly, lv, color=C[: len(items)])
ax.set_yticks(ly)
ax.set_yticklabels(ln, fontsize=10)
ax.set_xlabel("仓库数", fontsize=9)
for yy, vv in zip(ly, lv):
    ax.text(vv + max(lv) * 0.02, yy, str(vv), va="center", fontsize=10)
ax.set_xlim(0, max(lv) * 1.18)
ax.set_title("语言分布（按仓库数）", fontsize=12, fontweight="bold")
ax.text(0.99, 0.02, "※ 本轮 GitHub 网页档 16 仓未取到 language，计入「其他」",
        ha="right", va="bottom", fontsize=7, color="#6b7280", transform=ax.transAxes)

# —— 右上：近 14 天活跃 ——
ax = axes[0][1]
now = datetime.datetime.now(datetime.timezone.utc)
act = []
for r in merged:
    pa = r.get("pushed_at")
    if not pa:
        continue
    try:
        dt = datetime.datetime.fromisoformat(pa.replace("Z", "+00:00"))
    except ValueError:
        continue
    days = (now - dt).total_seconds() / 86400
    if 0 <= days <= 14:
        act.append((r["full_name"], days))
act.sort(key=lambda x: x[1])
if act:
    names = [fmt_short(n, 18) for n, _ in act[:8]][::-1]
    vals = [round(d, 2) for _, d in act[:8]][::-1]
    y = list(range(len(names)))
    ax.barh(y, vals, color="#2F80ED")
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9)
    ax.set_xlabel("距今天数（0=最近推送）", fontsize=9)
    ax.set_title("近 14 天活跃仓库 Top", fontsize=12, fontweight="bold")
else:
    ax.text(0.5, 0.5, "近 14 天无推送", ha="center", va="center")

# —— 左下：Star Top ——
ax = axes[1][0]
star = [r for r in sorted(merged, key=lambda r: -(r.get("stars") or 0))[:5] if r.get("stars")]
if star:
    names = [fmt_short(r["full_name"], 20) for r in star][::-1]
    vals = [r.get("stars") or 0 for r in star][::-1]
    y = list(range(len(names)))
    ax.barh(y, vals, color="#27AE60")
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9)
    ax.set_xlabel("Star 数", fontsize=9)
    ax.set_title("Star Top（两平台合并）", fontsize=12, fontweight="bold")
else:
    ax.text(0.5, 0.5, "暂无 Star", ha="center", va="center")

# —— 右下：概览 ——
ax = axes[1][1]
ax.axis("off")
g = sum(1 for r in merged if r.get("platform") == "github")
gi = len(merged) - g
langs = "、".join(k for k, _ in items[:3] if not k.startswith("其余"))
txt = ("总仓库：%d 个\n· GitHub（mc-lhz）：%d\n· Gitee（mc_lhz）：%d\n"
       "总Star：%d   总Fork：%d\n"
       "本次变化：4 项（GitHub 4 · Gitee 0）\n"
       "本次收录：14 次提交（含上期边界补记 2 次）\n"
       "主要语言：%s"
       % (len(merged), g, gi,
          sum(r.get("stars") or 0 for r in merged),
          sum(r.get("forks") or 0 for r in merged), langs))
ax.text(0.06, 0.96, txt, va="top", ha="left", fontsize=12.5, linespacing=1.85)
ax.text(0.06, 0.12, "Gitee 本期 API 403（Rate Limit），仓库基线沿用 12-14；\n"
                    "网页摘要「Last Updated」逐仓核对均为 12-13 及更早 → 判定无变化。",
        va="top", ha="left", fontsize=9, color="#b45309", linespacing=1.6)
ax.set_title("概览", fontsize=12, fontweight="bold")
fig.suptitle("mc-lhz（GitHub）× mc_lhz（Gitee）· 仓库贡献概览 · %s" % TODAY,
             fontsize=15, fontweight="bold")
ov = os.path.join(BASE, "chart_overview_20261221.png")
fig.savefig(ov, format="png")
plt.close(fig)
print("overview ->", ov, os.path.getsize(ov))

items4 = [
    {"full_name": "mc-lhz/XMYZ", "_change_type": "推送更新",
     "_commit": "feat: 新增厦门一中思明校区三维校园漫游（eb1aca3）",
     "_diff": {"files": ["xmyz-campus-3d/index.html", "xmyz-campus-3d/src/index.src.html",
                         "xmyz-campus-3d/data/campus.json", "xmyz-campus-3d/data/buildings.json",
                         "xmyz-campus-3d/tools/build_html.py", "xmyz-campus-3d/tests/report.json",
                         "xmyz_campus_3d_map.html", "xmyz_jiezhong_library_courts.litematic"],
               "add": 10328, "del": 0}},
    {"full_name": "mc-lhz/WpsHelper", "_change_type": "推送更新",
     "_commit": "merge: 合并远端阶段1-7逆向分析与本地 Python 屏幕笔（8769520）",
     "_diff": {"files": ["screenpen_py/main.py", "screenpen_py/core/strokes.py",
                         "screenpen_py/core/pressure.py", "screenpen_py/ui/sidebar.py",
                         "screenpen_py/ui/toolbar.py", "stage1/exports.csv",
                         "stage2/EXTRACTION_REPORT.md", "stage2/fake_server/FakeVstoServer.cs"],
               "add": 4925, "del": 0}},
    {"full_name": "mc-lhz/StudentMain", "_change_type": "推送更新",
     "_commit": "[阶段5] 原版教师端发现并列出学生端；补充一键回归与协议文档（6647e22）",
     "_diff": {"files": ["docs/PHASE5_original_teacher_student_e2e.md", "docs/PROTOCOL_ALIGNMENT.md",
                         "phase2/patch_original_clients.py", "phase2/run_original_e2e.py",
                         "phase2/launch_teacher_patched.py", "phase2/rebuild_teacher_msi.ps1",
                         "phase2/teacher_analysis/*.txt（22 份反编译）", "phase2/stub/apppolicy_stub.c"],
               "add": 8685, "del": 275}},
    {"full_name": "mc-lhz/LanClt", "_change_type": "推送更新",
     "_commit": "Add native LanCap32 screen transport and LanClt renderer（2df2cd4）",
     "_diff": {"files": ["src/ScreenX/ScreenX_capture.cpp", "bin/ScreenX.dll",
                         "docs/SCREEN_SHARING.md", "tools/teacher_native.cpp",
                         "tools/inject_receive.py", "tools/collect_lanstar.ps1"],
               "add": 591, "del": 72}},
]
rp = os.path.join(BASE, "chart_repo_20261221.png")
rm.make_repo_card(items4, rp)
print("repo ->", rp, os.path.getsize(rp))
