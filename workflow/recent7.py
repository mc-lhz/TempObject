#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""近 N 日仓库变更重跑：抓取近 N 日有推送仓库的提交信息与代码 diff，
按新契约生成精简正文、语言饼图、仓库详情图与 run_status.json（供发布端
AI 通读 diff 后按功能/仓库拆分绘制变更流程图并发布）。

用法: python3 recent7.py [--days 7]
产出:
  run_status.json   record_title / body / charts{overview,repo} / change_keys /
                    diff_files / detail_items / totals / source
  record_body.txt   精简正文（含自动化系统本次升级说明）
  chart_overview_*.png  2×2 仓库贡献概览报表（脚本生成）
  chart_repo_*.png  仓库详情图（原脚本方式，发布时放最后一张）
  diffs/7d_*.diff   每个近 N 日推送仓库最近 3 提交的代码 diff
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repo_monitor as rm

BASE = rm.BASE
STATUS = rm.STATUS
HISTORY = rm.HISTORY
TODAY = rm.TODAY
AUTO_UPDATE_KEY = "meta:auto-update@%s" % TODAY


def main():
    days = 7
    if "--days" in sys.argv:
        try:
            days = int(sys.argv[sys.argv.index("--days") + 1])
        except Exception:
            pass

    print("拉取两平台仓库…", flush=True)
    gh, gh_src = rm.fetch_github()
    gi = rm.fetch_gitee()
    all_data = {k: v for k, v in list(gh.items()) + list(gi.items())}
    merged = list(all_data.values())
    totals = {"github": len(gh), "gitee": len(gi),
              "stars": sum(r.get("stars") or 0 for r in merged),
              "forks": sum(r.get("forks") or 0 for r in merged),
              "langs": rm._top_langs(merged)}
    print("GitHub %d（来源 %s）/ Gitee %d" % (len(gh), gh_src, len(gi)), flush=True)

    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(days=days)
    recent = []
    for v in merged:
        pa = v.get("pushed_at")
        if not pa:
            continue
        try:
            dt = datetime.datetime.fromisoformat(pa.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt >= cutoff:
            recent.append(v)
    recent.sort(key=lambda x: x["pushed_at"], reverse=True)
    print("近 %d 日有推送的仓库: %d 个" % (days, len(recent)), flush=True)

    # 逐个抓取提交信息 + 代码 diff 落盘
    diff_dir = os.path.join(BASE, "diffs")
    diff_files, detail_items = [], []
    for v in recent:
        v["_change_type"] = "推送更新"
        df = rm.fetch_commit_diffs(v)
        if df:
            v["_diff"] = df
            v["_commit"] = df.get("latest") or ""
            v["_file_stat"] = "%d 个文件 +%d/−%d%s" % (
                len(df["files"]), df["add"], df["del"],
                "（截断）" if df["truncated"] else "")
            safe = v["full_name"].replace("/", "_")
            p = os.path.join(diff_dir, "7d_%s.diff" % safe)
            os.makedirs(diff_dir, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write("仓库: %s\n最近提交: %s\n文件数: %d（+%d/−%d）%s\n\n%s\n" % (
                    v["full_name"], v.get("_commit") or "",
                    len(df["files"]), df["add"], df["del"],
                    "（截断）" if df["truncated"] else "", df["diff_text"]))
            diff_files.append(p)
        else:
            v["_commit"] = rm.enrich_commit(v)
            v["_file_stat"] = ""
            diff_files.append("（diff 抓取失败）")
        detail_items.append({
            "type": "推送更新", "name": v["full_name"],
            "detail": "最新提交「%s」（%s）%s" % (
                v.get("_commit") or "获取失败", (v.get("pushed_at") or "")[:10],
                ("；变更 " + v["_file_stat"]) if v["_file_stat"] else "")})

    if not recent:
        print("近 %d 日无推送仓库" % days)
        return 1

    # 精简正文：近 N 日变化 + 自动化系统升级说明
    L = ["【GitHub / Gitee 近 %d 日仓库变化与自动化系统升级 · %s】" % (days, TODAY)]
    L.append("近 %d 日 %d 个仓库有推送更新：" % (days, len(recent)))
    for v in recent[:12]:
        cm = v.get("_commit") or ""
        cm_short = cm[:22] + "…" if len(cm) > 22 else cm
        fs = v.get("_file_stat") or ""
        L.append("· 推送更新：%s（最新提交「%s」%s）" % (
            v["full_name"], cm_short or "获取失败",
            ("；%s" % fs) if fs else ""))
    if len(recent) > 12:
        L.append("· 其余 %d 个仓库略…（详见配图）" % (len(recent) - 12))
    L.append("平台合计：GitHub %d / Gitee %d · Star %d · Fork %d"
             % (totals["github"], totals["gitee"], totals["stars"], totals["forks"]))
    L.append("")
    L.append("【自动化系统本次升级】")
    L.append("1. ssoToken 缓存复用：发布前先验证缓存 token，有效则跳过验证码环节")
    L.append("2. GitHub 防限流：直连 API 后新增直连网页兜底（网页无 API 配额），"
             "并保留镜像 API/镜像网页两级")
    L.append("3. API 配额减半：提交信息与代码 diff 共用一次列表请求")
    L.append("4. 限流自动顺延：命中限流且窗口≤15 分钟时等待重置后自动重试")
    L.append("（完整流程与变更详情详见配图）")
    summary = "\n".join(L)
    body_path = os.path.join(BASE, "record_body.txt")
    with open(body_path, "w", encoding="utf-8") as f:
        f.write(summary)

    # 固定图：语言饼图 + 仓库详情图（原脚本方式）
    ov_path = os.path.join(BASE, "chart_overview_%s.png" % TODAY.replace("-", ""))
    repo_path = os.path.join(BASE, "chart_repo_%s.png" % TODAY.replace("-", ""))
    try:
        rm.make_overview(merged, len(recent), ov_path)
        rm.make_repo_card(recent, repo_path)
    except Exception as e:
        print("固定图生成失败:", e)
        return 3

    # change_keys：近 N 日全部推送键（过滤已发布）+ 自动化升级键
    published = rm.published_keys(rm.load_history())
    change_keys = [rm.change_key("push", v) for v in recent
                   if rm.change_key("push", v) not in published]
    if AUTO_UPDATE_KEY not in published:
        change_keys.append(AUTO_UPDATE_KEY)

    title = "GitHub/Gitee 近 %d 日仓库变化与自动化系统升级（%s）" % (days, TODAY)
    st = {"run_at": TODAY, "ok": True, "changes": True,
          "changed_count": len(recent), "skipped_published": 0,
          "first_run": False, "charts": {"overview": ov_path, "repo": repo_path},
          "body": body_path, "record_title": title,
          "change_keys": change_keys, "pending": True,
          "diff_files": diff_files, "detail_items": detail_items,
          "totals": totals, "source": gh_src}
    with open(STATUS, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    print("完成 → 正文: %s\n概览报表: %s\n变更长图: %s\n待记录变化键 %d 条"
          % (body_path, ov_path, repo_path, len(change_keys)))
    print("---- 正文预览 ----")
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
