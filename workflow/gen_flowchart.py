#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「GitHub/Gitee 仓库每日总结自动化」流程图（首日记录配图）。

左：自动化创建完整过程；右：每日自动执行流程（含无变化/失败分支）。
输出：flow_<日期>.png（1920x1080）。
"""
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Polygon, FancyArrowPatch

for f in ("Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Zen Hei", "SimHei"):
    try:
        font_manager.findfont(f, fallback_to_default=False)
        plt.rcParams["font.sans-serif"] = [f, "DejaVu Sans"]
        break
    except Exception:
        continue
plt.rcParams["axes.unicode_minus"] = False

C = {"txt": "#1F2D3D", "blue": "#2F80ED", "blueF": "#EAF2FD",
     "green": "#27AE60", "greenF": "#E9F7EF",
     "orange": "#F2994A", "orangeF": "#FFF4E5",
     "red": "#EB5757", "redF": "#FDECEC", "gray": "#828282"}

TODAY = time.strftime("%Y-%m-%d")


def rbox(ax, x, y, w, h, text, fc=C["blueF"], ec=C["blue"], fs=10.5,
         lw=1.4, ls="-", ha="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.6,rounding_size=1.0",
                                fc=fc, ec=ec, lw=lw, linestyle=ls))
    ax.text(x + w / 2, y + h / 2, text, ha=ha, va="center", fontsize=fs,
            color=C["txt"], linespacing=1.35)


def oval(ax, cx, cy, w, h, text, fc=C["greenF"], ec=C["green"], fs=10.5):
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                boxstyle="round,pad=0.6,rounding_size=%f" % (h / 2),
                                fc=fc, ec=ec, lw=1.4))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            color=C["txt"], fontweight="bold", linespacing=1.3)


def diamond(ax, cx, cy, w, h, text, fs=10.5):
    ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2),
                          (cx - w / 2, cy)], closed=True, fc=C["orangeF"],
                         ec=C["orange"], lw=1.4))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            color=C["txt"], fontweight="bold", linespacing=1.3)


def arrow(ax, x1, y1, x2, y2, text=None, color=C["blue"], lw=1.6, fs=9.5,
          rad=0.0, tdx=0.0, tdy=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=13, color=color, lw=lw,
                                 linestyle=ls,
                                 connectionstyle="arc3,rad=%f" % rad))
    if text:
        ax.text((x1 + x2) / 2 + tdx, (y1 + y2) / 2 + tdy, text, fontsize=fs,
                color=color, ha="center", va="center", fontweight="bold")


def main(out):
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=150)
    ax.set_xlim(0, 1000)
    ax.set_ylim(0, 1000)
    ax.axis("off")
    fig.suptitle("GitHub / Gitee 仓库每日总结自动化 · 创建过程与每日执行流程（%s）"
                 % TODAY, fontsize=17, fontweight="bold", y=0.98)

    # ---------------- 左：自动化创建完整过程 ----------------
    ax.text(250, 952, "① 自动化创建完整过程", ha="center", fontsize=13,
            fontweight="bold", color=C["txt"])
    steps = [
        "需求确认：每日总结 GitHub/Gitee 仓库变化，有变化则发布 591iq 写实记录",
        "数据源探测：GitHub/Gitee API 可用性验证，接入镜像 Base32 子域反代方案",
        "监控脚本开发：三级降级拉取 + snapshot 基线对比（新增/移除/推送/其他）",
        "报表与正文生成：matplotlib 贡献报表 PNG + 自动生成简短发布正文",
        "登录链路实测：OCR 不可用 → 看图识别验证码（VisionLogin）换取 ssoToken",
        "端到端发布验证：发布记录并读回执，本人+1、本校+1、标题/正文/图片一致",
        "部署定时任务：创建每日 04:00 定时任务，有变化才发布、无变化仅汇总",
    ]
    y = 875
    for i, s in enumerate(steps, 1):
        rbox(ax, 40, y, 420, 58, "%d. %s" % (i, s), fs=9.8)
        if i < len(steps):
            arrow(ax, 250, y - 4, 250, y - 44)
        y -= 72
    oval(ax, 250, y - 34, 240, 44, "首日发布验证完成 ✓")
    arrow(ax, 250, y + 2, 250, y - 12)

    # ---------------- 右：每日自动执行流程 ----------------
    ax.text(760, 952, "② 每日自动执行流程（04:00）", ha="center", fontsize=13,
            fontweight="bold", color=C["txt"])

    oval(ax, 760, 905, 260, 44, "每日 04:00 定时触发")
    arrow(ax, 760, 882, 760, 846)

    rbox(ax, 560, 788, 400, 58,
         "拉取仓库元数据\nGitHub：直连 → 镜像API → 镜像网页 · Gitee：直连 API",
         fs=9.8)
    arrow(ax, 760, 788, 760, 746)

    rbox(ax, 560, 690, 400, 56,
         "与昨日基线 snapshot.json 对比\n识别 新增 / 移除 / 推送更新 / 其他变更",
         fs=9.8)
    arrow(ax, 760, 690, 760, 648)

    diamond(ax, 760, 580, 220, 96, "有变化？")
    arrow(ax, 870, 580, 936, 580, "否", color=C["gray"], tdy=6)
    rbox(ax, 938, 552, 58, 56, "仅输出汇总\n不发布", fc=C["greenF"],
         ec=C["green"], fs=9.2)
    arrow(ax, 967, 552, 967, 500, color=C["green"])
    oval(ax, 967, 478, 120, 38, "结束", fc=C["greenF"], ec=C["green"], fs=9.5)

    arrow(ax, 760, 532, 760, 500, "是", color=C["blue"], tdx=-12, tdy=4)

    rbox(ax, 600, 442, 320, 58, "生成贡献报表 PNG + 发布正文\n（chart_日期.png / record_body.txt）", fs=9.6)
    arrow(ax, 760, 442, 760, 400)

    rbox(ax, 590, 342, 340, 58, "登录 591iq：看图识别验证码\n（VisionLogin）换取 ssoToken", fs=9.6)
    arrow(ax, 760, 342, 760, 300)

    rbox(ax, 560, 242, 400, 58,
         "发布写实记录（正文 + 贡献报表 + 流程图）\n回执校验：本人记录 +1 / 本校可见 +1 / 字段一致",
         fs=9.6)
    arrow(ax, 760, 242, 760, 200)

    rbox(ax, 610, 142, 300, 58, "更新基线 snapshot.json\n次日继续对比", fs=9.6)
    arrow(ax, 760, 142, 760, 104)
    oval(ax, 760, 84, 120, 38, "结束", fs=9.5)

    # 异常处理说明（虚线注释框）
    rbox(ax, 560, 20, 400, 44,
         "异常处理：拉取失败 → 等待 5 分钟重试 1 次 → 仍失败则汇报原因（不发布、不更新基线）",
         fc="white", ec=C["red"], fs=9.2, ls="--")

    fig.tight_layout(rect=[0, 0, 1, 0.955])
    fig.savefig(out, format="png")
    plt.close(fig)
    print("流程图已生成:", out)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else \
        "flow_%s.png" % TODAY.replace("-", "")
    main(out)
