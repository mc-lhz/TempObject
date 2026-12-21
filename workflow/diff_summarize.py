#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diff_summarize.py —— 每日代码 diff 的结构化摘要生成器（P0-2：AI 上下文瘦身）。

把 repo_monitor.py 落盘的 diffs/*.diff 解析为结构化摘要：
  - 每仓库：最近提交、文件统计、提交列表（sha + subject）
  - 每文件：增删行、hunk 头、变更行（-/+ 逐行摘录）、关键符号（函数名等）
  - 输出 diff_summary_YYYYMMDD.json，并把摘要写入 run_status.json 的 diff_summaries 字段

用法：
  python3 diff_summarize.py                 # 解析今天的 diffs/*.diff，产出摘要
  python3 diff_summarize.py --date 20261008 # 指定日期

AI 发布阶段优先读摘要（diff_summary_YYYYMMDD.json），需要细节再回读原始 .diff 文件。
"""
import glob
import json
import os
import re
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
STATUS = os.path.join(BASE, "run_status.json")
DIFF_DIR = os.path.join(BASE, "diffs")


def parse_diff(path):
    """解析单个 .diff 文件 → 结构化 dict。失败返回 None。"""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        return {"error": str(e)}
    lines = text.splitlines()
    # 头部：仓库 / 最近提交 / 文件数
    head = {"repo": "", "latest": "", "file_stat": ""}
    i = 0
    for key, lab in (("repo", "仓库:"), ("latest", "最近提交:"), ("file_stat", "文件数:")):
        while i < len(lines) and lab not in lines[i]:
            i += 1
        if i < len(lines):
            head[key] = lines[i].split(":", 1)[1].strip()
            i += 1
    # 定位 patch 起点（## c5770ef 或 ### 文件 或 diff --git）
    start = None
    for j in range(i, len(lines)):
        if lines[j].startswith("### ") or lines[j].startswith("diff --git"):
            start = j
            break
    if start is None:
        return {**head, "commits": [], "files": [], "total_add": 0, "total_del": 0,
                "truncated": False, "raw_len": len(text)}

    # 提交列表：行首 "### <sha7>"
    commits = []
    m = re.search(r"^([0-9a-f]{7,40})", "\n".join(lines[start:start + 4]))
    for line in lines[start:]:
        cm = re.match(r"^([0-9a-f]{7,40})\s*$", line)
        if cm and len(line.strip()) >= 7:
            if not any(c["sha"] == cm.group(1)[:7] for c in commits):
                commits.append({"sha": cm.group(1)[:7]})
    # subject：从 "Subject: [PATCH] ..." 或头部行提取
    for line in lines:
        sm = re.match(r"Subject: \[PATCH\] (=?UTF-8?q?)?(.+)", line)
        if sm:
            subj = sm.group(2)
            if "=?UTF-8" in subj or subj.startswith("="):
                continue
            if commits:
                commits[0]["subject"] = subj.strip()[:80]

    # 文件级解析：按文件名合并（跨提交同名文件聚合），add/del 优先用 ### 标注（去符号），
    # 无标注时用逐行统计兜底
    files = {}
    order = []
    cur = None
    for line in lines[start:]:
        fm = re.match(r"^### (.+?) \(\+(\d+)/(-\d+|\d+)\)$", line)
        dm = re.match(r"^diff --git a/(.+?) b/", line)
        if fm:
            p = fm.group(1)
            if p not in files:
                files[p] = {"path": p, "add": int(fm.group(2)),
                            "del": abs(int(fm.group(3))),
                            "hunks": [], "changed_lines": [], "_counted": False}
                order.append(p)
            cur = files[p]
            continue
        if dm:
            p = dm.group(1)
            if p not in files:
                files[p] = {"path": p, "add": 0, "del": 0,
                            "hunks": [], "changed_lines": [], "_counted": False}
                order.append(p)
            cur = files[p]
            continue
        if cur is None:
            continue
        hm = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)$", line)
        if hm:
            cur["hunks"].append({"new_start": int(hm.group(1)), "head": line,
                                 "symbol": _symbol_of(hm.group(2).strip())})
            continue
        if line.startswith("+++") or line.startswith("---") or line.startswith("\\ "):
            continue
        if line.startswith("+") or line.startswith("-"):
            cur["changed_lines"].append({"sign": line[0], "text": line[1:].rstrip()[:200]})
    # 无 ### 标注的文件：逐行统计 add/del
    for f in files.values():
        if f["_counted"] is False and not f["add"] and not f["del"]:
            f["add"] = sum(1 for cl in f["changed_lines"] if cl["sign"] == "+")
            f["del"] = sum(1 for cl in f["changed_lines"] if cl["sign"] == "-")
        f.pop("_counted", None)
    flist = [files[k] for k in order]
    # 仓库级统计优先取头部「文件数: N（+X/−Y）」标注（权威），缺失时逐文件求和
    fm_h = re.search(r"文件数: (\d+)（\+(\d+)/([−-]?\d+)）", text)
    if fm_h:
        total_add = int(fm_h.group(2))
        total_del = abs(int(fm_h.group(3).replace("−", "-")))
        truncated = "（截断）" in text
    else:
        total_add = sum(f["add"] for f in flist)
        total_del = sum(f["del"] for f in flist)
        truncated = False
    return {**head, "commits": commits, "files": flist,
            "total_add": total_add, "total_del": total_del,
            "truncated": truncated, "raw_len": len(text)}


def _symbol_of(head):
    """从 hunk 头提取函数/符号名：@@ ... @@ def foo( / @@ ... @@ bar( / @@ ... @@ class Foo"""
    m = re.search(r"def\s+([A-Za-z_]\w*)", head)
    if m:
        return m.group(1)
    m = re.search(r"class\s+([A-Za-z_]\w*)", head)
    if m:
        return m.group(1)
    m = re.search(r"@\s+([A-Za-z_]\w*)", head)
    if m:
        return m.group(1)
    return ""


def make_hint(repo):
    """一行式「值得展开」提示：基于文件数/符号/增删行判断。"""
    n = len(repo["files"])
    syms = sorted({h.get("symbol") for f in repo["files"] for h in f.get("hunks", [])
                   if h.get("symbol")})
    if n == 0:
        if repo.get("file_stat"):
            return "仅头部统计（无 patch 内容，多为 Gitee API 或二进制）：%s" % repo["file_stat"]
        return "无文件级 patch（可能仅元数据/二进制）"
    part = "关键符号: %s" % ", ".join(syms[:6]) if syms else "无关键符号（多为文档/配置）"
    return "%d 个文件（+%d/−%d）· %s" % (n, repo["total_add"], repo["total_del"], part)


def main():
    date_arg = ""
    if len(sys.argv) > 2 and sys.argv[1] == "--date":
        date_arg = sys.argv[2]
    else:
        date_arg = time.strftime("%Y%m%d")
    pat = os.path.join(DIFF_DIR, "%s_*.diff" % date_arg)
    paths = sorted(glob.glob(pat))
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "date": date_arg,
           "repos": []}
    for p in paths:
        r = parse_diff(p)
        if not r or "repo" not in r or not r["repo"]:
            continue
        r["hint"] = make_hint(r)
        out["repos"].append(r)
    if not out["repos"]:
        print("未找到 %s 的 diff 文件（%s）" % (date_arg, pat))
        return 1
    sum_path = os.path.join(BASE, "diff_summary_%s.json" % date_arg)
    with open(sum_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    # 写入 run_status.json 的 diff_summaries 字段
    if os.path.exists(STATUS):
        try:
            st = json.load(open(STATUS, encoding="utf-8"))
            st["diff_summaries"] = os.path.abspath(sum_path)
            with open(STATUS, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False, indent=1)
        except Exception as e:
            print("写入 run_status.json 失败: %s" % e)
    print("已生成 %s（%d 个仓库）" % (sum_path, len(out["repos"])))
    for r in out["repos"]:
        print("  - %s：%s" % (r["repo"], r.get("hint", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
