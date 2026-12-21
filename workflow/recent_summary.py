#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""近期仓库变化总结（首次提交用）：近 N 天推送/新建/Star 变化 → recent_body.txt。

数据：实时拉取 GitHub/Gitee API（含 created_at），与 snapshot.json 对比 Star 变化。
"""
import base64
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(BASE, "snapshot.json")
OUT = os.path.join(BASE, "recent_body.txt")
GH_API = "https://api.github.com"
GITEE_API = "https://gitee.com/api/v5"
GH_MIRROR_API = "https://MFYGSLTHNF2GQ5LCFZRW63I.mc-lhz.de5.net"
GH_MIRROR_WEB = "https://M5UXI2DVMIXGG33N.mc-lhz.de5.net"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) 591iq-recent/1.0"}
DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 7


def http_get(url, timeout=20, retries=2):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:                      # noqa: BLE001
            last = e
            if i < retries - 1:
                time.sleep(6)
    raise last


def api_json(url):
    data = json.loads(http_get(url))
    if isinstance(data, dict) and data.get("message"):
        raise RuntimeError(data["message"][:120])
    return data


def norm_t(s):
    if not s:
        return None
    s = str(s).strip().replace("Z", "+00:00")
    try:
        return datetime.datetime.fromisoformat(s).astimezone(
            datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return s


def fetch_gh():
    try:
        return api_json(GH_API + "/users/mc-lhz/repos?per_page=100"), "api"
    except Exception:
        pass
    try:
        return api_json(GH_MIRROR_API + "/users/mc-lhz/repos?per_page=100"), "mirror-api"
    except Exception:
        pass
    return _fetch_gh_html(), "mirror-html"


def _fetch_gh_html():
    """镜像网页兜底：近 N 天分析只需 仓库名/推送时间/语言。"""
    repos = []
    for page in (1, 2, 3):
        url = GH_MIRROR_WEB + "/mc-lhz?tab=repositories&page=%d" % page
        html = http_get(url)
        parts = re.split(
            r'href="/([^"/]+/[^"/]+)"[^>]*itemprop="name codeRepository"', html)
        found = 0
        for i in range(1, len(parts), 2):
            name, seg = parts[i], parts[i + 1][:5000]
            m = re.search(r'<relative-time datetime="([^"]+)"', seg)
            m2 = re.search(r'itemprop="programmingLanguage">([^<]+)</span>', seg)
            repos.append({
                "full_name": name,
                "pushed_at": norm_t(m.group(1)) if m else None,
                "created_at": None,
                "stargazers_count": 0, "forks_count": 0,
                "language": m2.group(1).strip() if m2 else None,
            })
            found += 1
        if found < 30:
            break
    if not repos:
        raise RuntimeError("镜像网页解析失败")
    return repos


def fetch_gitee():
    return api_json(GITEE_API + "/users/mc_lhz/repos?per_page=100")


def main():
    gh, gh_src = fetch_gh()
    gi = fetch_gitee()
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(days=DAYS)

    old = {}
    if os.path.exists(SNAP):
        try:
            old = json.load(open(SNAP, encoding="utf-8")).get("repos", {})
        except Exception:
            old = {}

    pushed, created, starup = [], [], []
    for src, repos in (("GitHub", gh), ("Gitee", gi)):
        for r in repos:
            fn = r.get("full_name")
            key = src.lower() + "/" + fn
            p = norm_t(r.get("pushed_at"))
            c = norm_t(r.get("created_at"))
            if p:
                try:
                    if datetime.datetime.fromisoformat(p) >= cutoff:
                        pushed.append((src, fn, p[:10],
                                       r.get("language") or "无语言"))
                except ValueError:
                    pass
            if c:
                try:
                    if datetime.datetime.fromisoformat(c) >= cutoff:
                        created.append((src, fn, c[:10]))
                except ValueError:
                    pass
            st_now = r.get("stargazers_count") or 0
            if key in old:
                st_old = old[key].get("stars") or 0
                if st_now > st_old:
                    starup.append((src, fn, st_old, st_now))

    pushed.sort(key=lambda x: x[2], reverse=True)
    L = ["【GitHub / Gitee 仓库近期动态 · %s】" % time.strftime("%Y-%m-%d")]
    L.append("近 %d 天共有 %d 个仓库有推送更新：" % (DAYS, len(pushed)))
    gh_p = [x for x in pushed if x[0] == "GitHub"]
    gi_p = [x for x in pushed if x[0] == "Gitee"]
    if gh_p:
        L.append("· GitHub（%d 个）：%s" % (
            len(gh_p),
            "、".join("%s（%s）" % (x[1], x[2][5:]) for x in gh_p)))
    if gi_p:
        L.append("· Gitee（%d 个）：%s" % (
            len(gi_p),
            "、".join("%s（%s）" % (x[1], x[2][5:]) for x in gi_p)))
    if created:
        L.append("近 %d 天新建仓库：%s" % (
            DAYS, "、".join("%s（%s）" % (x[1], x[2][5:]) for x in created)))
    if starup:
        L.append("Star 增长：%s" % "、".join(
            "%s %d→%d" % (x[1], x[2], x[3]) for x in starup))
    L.append("平台合计 %d 个仓库（GitHub %d / Gitee %d），总 Star %d、总 Fork %d；"
             "主要语言 Python、JavaScript、HTML。（详见贡献报表配图）"
             % (len(gh) + len(gi), len(gh), len(gi),
                sum(r.get("stargazers_count") or 0 for r in gh + gi),
                sum(r.get("forks_count") or 0 for r in gh + gi)))
    L.append("（每日自动监控生成 · 数据来源 GitHub/Gitee%s）" %
             ("（镜像）" if gh_src != "api" else ""))
    body = "\n".join(L)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(body)
    print(body)
    print("---")
    print("已写入:", OUT)


if __name__ == "__main__":
    main()
