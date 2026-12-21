#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitHub(mc-lhz) / Gitee(mc_lhz) 仓库每日监控。

流程：拉取两平台仓库元数据 -> 与 snapshot.json 基线对比 -> 读取 publish_history.json
      已发布记录，仅保留「未发布过的新变化」 -> 有新的变化则生成发布正文(record_body.txt)
      与贡献图表(chart_YYYYMMDD.png)，并输出 run_status.json 供发布端读取。

发布契约（2026-10-04 加入）：
  1. 发布前读取 publish_history.json（含此前每次已发布的变化键与正文），
     确认本次变化项是新的、此前未发布过，才生成待发布内容；重复项不发布。
  2. 正文必须总结具体贡献内容（最新提交信息 / 仓库描述 / Star 变化等），
     不能只有贡献数量。
  3. 图表必须包含本次变化明细（具体仓库与内容），不能只有汇总数据。
  发布成功后由调用方执行 `repo_monitor.py --mark-published` 把本次变化键记入历史。

GitHub 访问策略（按顺序尝试，防限流）：
  1) 直连 https://api.github.com（限流剩余≤900s 时等待到窗口重置后重试一次）
  2) 直连 https://github.com/mc-lhz?tab=repositories 网页（无 API 配额限制）
  3) 镜像 API https://MFYGSLTHNF2GQ5LCFZRW63I.mc-lhz.de5.net（Base32(api.github.com).mc-lhz.de5.net）
  4) 镜像网页 https://M5UXI2DVMIXGG33N.mc-lhz.de5.net/mc-lhz?tab=repositories（Base32(github.com)）
Gitee 直接访问 API。

退出码：0=有新的未发布变化(已生成正文与图表) 1=无变化或变化均已发布
        2=拉取失败 3=图表/正文生成失败
"""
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
STATUS = os.path.join(BASE, "run_status.json")
HISTORY = os.path.join(BASE, "publish_history.json")
LOGFILE = os.path.join(BASE, "daily_run.log")
TODAY = time.strftime("%Y-%m-%d")

FEEDBACK_API = "https://feedback.mclhz.de5.net/api/feedback"

GH_API = "https://api.github.com"
GITEE_API = "https://gitee.com/api/v5"
GH_WEB = "https://github.com"                                          # 直连网页（新增）
GH_MIRROR_API = "https://MFYGSLTHNF2GQ5LCFZRW63I.mc-lhz.de5.net"   # Base32(api.github.com)
GH_MIRROR_WEB = "https://M5UXI2DVMIXGG33N.mc-lhz.de5.net"          # Base32(github.com)

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) 591iq-daily-monitor/1.0"}

# description 不参与对比：网页降级时描述字段与 API 基线不同会批量误报 meta 噪声
FIELDS = ("pushed_at", "updated_at", "stars", "forks", "language")


# ---------------------------------------------------------------- 网络
class _RateLimited(Exception):
    """GitHub API 限流（403），带窗口重置时间。"""

    def __init__(self, reset_epoch=None):
        self.reset_epoch = reset_epoch
        super().__init__("GitHub API rate limited")


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 403:
            reset = e.headers.get("X-RateLimit-Reset")
            raise _RateLimited(int(reset) if reset and str(reset).isdigit() else None)
        raise
    except urllib.error.URLError as e:
        raise RuntimeError("网络错误: %s" % e)


def norm_t(s):
    """归一化时间到 UTC ISO（Z 结尾）。兼容 "…Z"、"… UTC"/"… GMT"、"… +0800" 等格式。"""
    if not s:
        return None
    s = str(s).strip()
    if s.endswith(" UTC") or s.endswith(" GMT"):
        s = s[:-4] + "+00:00"
    s = s.replace("Z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(s)
        return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return s


# ---------------------------------------------------------------- 日志与告警（P1-1）
def log_run(exit_code, note=""):
    """把每次运行追加进 daily_run.log（时间 / 退出码 / 备注）。"""
    try:
        ts = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write("%s exit=%d %s\n" % (ts, exit_code, note))
    except Exception as e:
        print("写日志失败: %s" % e, file=sys.stderr)


def alert_feedback(title, body):
    """把一条告警 POST 到邮件反馈系统（message 必填）。成功返回 True。"""
    try:
        payload = json.dumps({"message": "%s\n\n%s" % (title, body),
                              "name": "591iq-daily-monitor"},
                             ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            FEEDBACK_API, data=payload,
            headers={"Content-Type": "application/json", **UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200
    except Exception as e:
        print("告警发送失败: %s" % e, file=sys.stderr)
        return False


def api_json(url):
    data = json.loads(http_get(url))
    if isinstance(data, dict) and data.get("message"):
        raise RuntimeError("API 返回错误: %s" % data["message"][:120])
    return data


# ---------------------------------------------------------------- 拉取
def fetch_github():
    """返回 {platform/full_name: repo_dict}。四级降级（防限流）：
    直连 API →（限流剩余≤900s 等待重置后重试一次）→ 直连 github.com 网页
    → 镜像 API → 镜像网页。"""
    try:
        repos = api_json(GH_API + "/users/mc-lhz/repos?per_page=100&sort=updated")
        src = "api"
    except _RateLimited as e:
        wait = 0
        if e.reset_epoch:
            wait = int(e.reset_epoch) - int(time.time())
        if 0 < wait <= 900:
            print("GitHub API 限流，等待 %d 秒后重试…" % wait, flush=True)
            time.sleep(wait + 5)
            try:
                repos = api_json(GH_API + "/users/mc-lhz/repos?per_page=100&sort=updated")
                src = "api"
            except Exception:
                repos = _fetch_github_web(GH_WEB)
                src = "web"
        else:
            print("GitHub API 限流窗口过长（%ds），改走直连网页" % wait, flush=True)
            repos = _fetch_github_web(GH_WEB)
            src = "web"
    except Exception:
        try:
            repos = _fetch_github_web(GH_WEB)
            src = "web"
        except Exception:
            try:
                repos = api_json(GH_MIRROR_API + "/users/mc-lhz/repos?per_page=100&sort=updated")
                src = "mirror-api"
            except Exception:
                repos = _fetch_github_web(GH_MIRROR_WEB)
                src = "mirror-html"
    out = {}
    for r in repos:
        rec = {
            "platform": "github", "full_name": r.get("full_name"),
            "pushed_at": norm_t(r.get("pushed_at")),
            "updated_at": norm_t(r.get("updated_at")),
            "created_at": norm_t(r.get("created_at")),
            "stars": r.get("stargazers_count"),
            "forks": r.get("forks_count"),
            "language": r.get("language"),
            "description": (r.get("description") or "")[:120],
        }
        out["github/" + rec["full_name"]] = rec
    if src in ("web", "mirror-html"):
        _fill_real_push(out)
    return out, src


def _fetch_github_web(base):
    """网页兜底：解析仓库名/最近推送/语言（分页 3 页，每页 30）。base 可为直连或镜像。"""
    repos = []
    for page in (1, 2, 3):
        url = base + "/mc-lhz?tab=repositories&page=%d" % page
        html = http_get(url)
        parts = re.split(
            r'href="/([^"/]+/[^"/]+)"[^>]*itemprop="name codeRepository"', html)
        found = 0
        for i in range(1, len(parts), 2):
            name, seg = parts[i], parts[i + 1][:5000]
            m = re.search(r'<relative-time datetime="([^"]+)"', seg)
            m2 = re.search(r'itemprop="programmingLanguage">([^<]+)</span>', seg)
            # 卡片上的 <relative-time> 语义是「最近更新」（updated），不是推送时间，
            # 不能冒充 pushed_at（2026-10-15 修复：此前误当 pushed_at 导致概览
            # 「近14天活跃仓库Top」显示的是更新时间、最新推送仓库不出现）。
            repos.append({
                "full_name": name,
                "pushed_at": None,              # 真实推送时间由 _fill_real_push 补抓
                "updated_at": norm_t(m.group(1)) if m else None,
                "created_at": None,
                "stars": None, "forks": None,   # 网页兜底拿不到真实值，置 None 不参与对比
                "language": None,               # 避免与 API 基线产生数据源不一致的误报
                "description": None,
            })
            found += 1
        if found < 30:
            break
    if not repos:
        raise RuntimeError("网页解析失败: %s" % base)
    return repos


def _user_activity_pushes(max_items=100):
    """用户级活动 Atom feed 取各仓库最近一次真实推送/创建时间（无 API 配额）。

    feed 事件含 PushEvent / CreateEvent / ReleaseEvent，其 <published> 即
    事件发生时间（真实推送时刻）。返回 {repo_name: iso_utc}；feed 新的在前，
    同一仓库只保留最早出现（即最新一次）的事件。直连失败再试镜像网页。

    注意：仓库级 commits.atom 的 <updated> 是「提交作者时间」而非推送时间
    （实测 cc2e487 提交于 09-30、10-13 才 push，feed 却显示 09-30），
    不可用作 pushed_at；用户级 feed 的 PushEvent 时间才是真实推送时间
    （2026-10-15 实测修正）。
    """
    import re
    import html as _h
    for base in (GH_WEB, GH_MIRROR_WEB):
        try:
            text = http_get("%s/mc-lhz.atom?max=%d" % (base, max_items), timeout=20)
        except Exception:
            continue
        out = {}
        for e in re.findall(r"<entry>([\s\S]*?)</entry>", text):
            # GitHub 用户 feed 无 <category>，事件类型从 title 判断：
            # "pushed <repo>" / "created repository <repo>" / "released <ver> at <owner>/<repo>"
            um = re.search(r"<published>\s*([^<]+?)\s*</published>", e)
            tm = re.search(r"<title[^>]*>\s*([^<]+?)\s*</title>", e)
            if not um or not tm:
                continue
            t = _h.unescape(tm.group(1)).strip()
            m = re.search(r"pushed\s+(\S+)|created\s+repository\s+(\S+)|released\s+\S+\s+at\s+(\S+)", t)
            if not m:
                continue            # branch/tag 创建、star、fork 等不算仓库推送
            repo = (m.group(1) or m.group(2) or m.group(3))
            repo = repo.split("/")[-1]
            if not repo:
                continue
            ts = norm_t(um.group(1))
            if not ts:
                continue
            # feed 顺序并非严格时间倒序，显式取各仓库最新一次事件时间
            if repo not in out or out[repo] < ts:
                out[repo] = ts
        if out:
            return out
    return {}


def _fill_real_push(recs, window_days=30):
    """网页降级档：用用户级活动 feed 补抓真实推送时间。

    出现在 feed 的仓库 → pushed_at=事件时间（_push_src=user-feed，真实）；
    未出现在 feed 但 updated_at 在 window_days 天内 → updated_at 兜底
    （_push_approx=1，概览图对近似值加星号标注）；其余保持 None。

    注意：必须在更新基线前调用，否则基线里的 GitHub pushed_at 与真实值
    不一致会误报大量「推送变化」（2026-10-15 修复）。
    """
    pushes = _user_activity_pushes()
    now = datetime.datetime.now(datetime.timezone.utc)
    for k, rec in recs.items():
        if rec.get("pushed_at"):        # API/镜像档已有真实值
            continue
        fn = k[len("github/"):] if k.startswith("github/") else rec["full_name"]
        repo = fn.split("/")[-1]
        if repo in pushes:
            rec["pushed_at"] = pushes[repo]
            rec["_push_src"] = "user-feed"
            continue
        ua = rec.get("updated_at")
        if not ua:
            continue
        try:
            dt = datetime.datetime.fromisoformat(ua.replace("Z", "+00:00"))
        except ValueError:
            continue
        if (now - dt).total_seconds() / 86400 <= window_days:
            rec["pushed_at"] = rec["updated_at"]
            rec["_push_approx"] = 1


def fetch_gitee():
    repos = api_json(GITEE_API + "/users/mc_lhz/repos?per_page=100&sort=updated")
    out = {}
    for r in repos:
        rec = {
            "platform": "gitee", "full_name": r.get("full_name"),
            "pushed_at": norm_t(r.get("pushed_at")),
            "updated_at": norm_t(r.get("updated_at")),
            "created_at": norm_t(r.get("created_at")),
            "stars": r.get("stargazers_count"),
            "forks": r.get("forks_count"),
            "language": r.get("language"),
            "description": (r.get("description") or "")[:120],
        }
        out["gitee/" + rec["full_name"]] = rec
    return out


def _web_commit_info(fn):
    """网页降级：Atom feed 取最新提交信息（无 API 配额），失败返回 None。

    返回 {"sha":.., "commit":.., "author":..}。直连失败再试镜像网页。
    """
    import re
    import html as _h
    for base in (GH_WEB, GH_MIRROR_WEB):
        try:
            text = http_get("%s/%s/commits.atom" % (base, fn), timeout=20)
        except Exception:
            continue
        m = re.search(r"<id>tag:github\.com,2008:Grit::Commit/([0-9a-f]+)</id>", text)
        if not m:
            continue
        sha = m.group(1)
        # 只取第一个 <entry> 内的 <title>（feed 级 title 是仓库名，不是提交信息）
        tm = re.search(r"<entry>[\s\S]*?<title>\s*([^<]+?)\s*</title>", text)
        nm = re.search(r"<name>([^<]+)</name>", text)
        cm = _h.unescape(tm.group(1) if tm else "").strip()[:60]
        who = _h.unescape(nm.group(1) if nm else "").strip()
        if sha:
            return {"sha": sha, "commit": cm, "author": who}
    return None


def _web_commit_diff(fn, max_commits=3, cap_per_repo=150000):
    """网页降级：Atom feed 取最近 N 个 sha，逐个拉 <commit>.patch 解析 diff。

    返回与 fetch_commit_diffs 同构的 dict；任一环节失败返回 None。
    直连网页失败再试镜像网页。
    """
    import re
    import html as _h
    for base in (GH_WEB, GH_MIRROR_WEB):
        try:
            text = http_get("%s/%s/commits.atom" % (base, fn), timeout=20)
        except Exception:
            continue
        shas = re.findall(r"<id>tag:github\.com,2008:Grit::Commit/([0-9a-f]+)</id>", text)
        if not shas:
            continue
        shas = shas[:max_commits]
        tm = re.search(r"<entry>[\s\S]*?<title>\s*([^<]+?)\s*</title>", text)
        nm = re.search(r"<name>([^<]+)</name>", text)
        latest = _h.unescape(tm.group(1) if tm else "").strip()[:60]
        who = _h.unescape(nm.group(1) if nm else "").strip()
        latest = ("%s（%s · %s）" % (latest, shas[0][:7], who)) if latest else shas[0][:7]
        files, parts, total_add, total_del = [], [], 0, 0
        used, truncated = 0, False
        ok = True
        # 只统计最新提交（shas[0]）的 patch：多提交合并会把「大提交+删除」等
        # 历史变更误并进本次统计（2026-10-14 实测被 248 文件旧 patch 淹没）。
        # 最近 N 个 sha 仅用于确认仓库确实有该提交链，不参与 diff 合并。
        for i, sha in enumerate(shas):
            if i != 0:
                continue
            try:
                patch = http_get("%s/%s/commit/%s.patch" % (base, fn, sha), timeout=25)
            except Exception:
                ok = False
                break
            m = re.search(r"(\d+) file[s]? changed(?:, (\d+) insertions?\(\+\))?(?:, (\d+) deletions?\(-\))?", patch)
            if m:
                total_add += int(m.group(2) or 0)
                total_del += int(m.group(3) or 0)
            fnames = re.findall(r"^diff --git a/(.+?) b/", patch, re.M)
            for fname in fnames:
                if fname not in files:
                    files.append(fname)
            if patch and used < cap_per_repo:
                chunk = patch[:6000]
                parts.append("### %s\n%s" % (sha[:7], chunk))
                used += len(chunk)
            elif patch:
                truncated = True
        if ok and files:
            return {"commits": len(shas), "files": files, "add": total_add,
                    "del": total_del, "diff_text": "\n".join(parts),
                    "truncated": truncated or used >= cap_per_repo, "latest": latest}
    return None


def enrich_commit(v):
    """为推送更新的仓库取最新提交信息（GitHub 带镜像降级），失败返回空串。"""
    fn = v["full_name"]
    try:
        if v["platform"] == "github":
            try:
                cs = api_json(GH_API + "/repos/%s/commits?per_page=1" % fn)
            except Exception:
                try:
                    cs = api_json(GH_MIRROR_API + "/repos/%s/commits?per_page=1" % fn)
                except Exception:
                    w = _web_commit_info(fn)
                    if w:
                        cm = w["commit"] or ""
                        if cm:
                            return "%s（%s · %s）" % (cm, w["sha"][:7], w["author"])
                        return w["sha"][:7] or "（无提交信息）"
                    return ""
        else:
            cs = api_json(GITEE_API + "/repos/%s/commits?per_page=1" % fn)
        c = cs[0]
        cm = ((c.get("commit") or {}).get("message") or "").splitlines()[0].strip()[:60]
        sha = (c.get("sha") or "")[:7]
        who = ((c.get("commit") or {}).get("author") or {}).get("name") or ""
        if cm:
            return "%s（%s · %s）" % (cm, sha, who)
        return sha or "（无提交信息）"
    except Exception:
        return ""


def fetch_commit_diffs(v, max_commits=3, cap_per_repo=150000):
    """抓取推送仓库最近若干提交的变更 diff（供 AI 深度分析用）。

    返回 {"commits":N, "files":[...], "add":X, "del":Y,
          "diff_text":..., "truncated":bool}；失败返回 None。
    每个文件 patch 截取前 6000 字符，单仓库总 diff 上限 cap_per_repo。
    """
    fn = v["full_name"]
    try:
        if v["platform"] == "github":
            try:
                cs = api_json(GH_API + "/repos/%s/commits?per_page=%d" % (fn, max_commits))
                base = GH_API
            except Exception:
                try:
                    cs = api_json(GH_MIRROR_API + "/repos/%s/commits?per_page=%d" % (fn, max_commits))
                    base = GH_MIRROR_API
                except Exception:
                    return _web_commit_diff(fn, max_commits, cap_per_repo)
        else:
            cs = api_json(GITEE_API + "/repos/%s/commits?per_page=%d" % (fn, max_commits))
            base = GITEE_API
    except Exception:
        return None
    total_add = total_del = 0
    files = []
    parts = []
    used = 0
    truncated = False
    for c in cs:
        sha = c.get("sha", "")
        try:
            detail = api_json(base + "/repos/%s/commits/%s" % (fn, sha))
        except Exception:
            continue
        for f in detail.get("files") or []:
            fname = f.get("filename", "")
            add = f.get("additions") or 0
            dele = f.get("deletions") or 0
            total_add += add
            total_del += dele
            if fname not in files:
                files.append(fname)
            patch = f.get("patch") or ""
            if patch and used < cap_per_repo:
                chunk = patch[:6000]
                parts.append("### %s (+%d/-%d)\n%s" % (fname, add, dele, chunk))
                used += len(chunk)
            elif patch:
                truncated = True
    if used >= cap_per_repo:
        truncated = True
    if not files:
        return None
    # 顺带解析最新提交信息（与 diff 共用一次列表请求，省一半配额）
    latest = ""
    if cs:
        c = cs[0]
        cm = ((c.get("commit") or {}).get("message") or "").splitlines()[0].strip()[:60]
        sha = (c.get("sha") or "")[:7]
        who = ((c.get("commit") or {}).get("author") or {}).get("name") or ""
        if cm:
            latest = "%s（%s · %s）" % (cm, sha, who)
        elif sha:
            latest = sha
    return {"commits": len(cs), "files": files, "add": total_add, "del": total_del,
            "diff_text": "\n".join(parts), "truncated": truncated, "latest": latest}


# ---------------------------------------------------------------- 对比与去重
def diff(old, new):
    added, removed, pushed, meta = [], [], [], []
    for k, v in new.items():
        if k not in old:
            added.append(v)
            continue
        o = old[k]
        if v.get("pushed_at") and v["pushed_at"] != o.get("pushed_at"):
            pushed.append(v)
        else:
            changed = False
            for f in FIELDS:
                nv, ov = v.get(f), o.get(f)
                if nv is None or ov is None:
                    continue          # 任一侧数据缺失（降级兜底）不参与对比，防双向误报
                if nv != ov:
                    changed = True
                    break
            if changed:
                v["_detail"] = _meta_detail(o, v)
                meta.append(v)
    for k, v in old.items():
        if k not in new:
            removed.append(v)
    return added, removed, pushed, meta


def _meta_detail(o, v):
    bits = []
    for f in ("stars", "forks"):
        nv, ov = v.get(f), o.get(f)
        if nv is not None and ov is not None and nv != ov:
            bits.append("%s %s→%s" % (f, ov, nv))
    for f in ("language",):
        nv, ov = v.get(f), o.get(f)
        if nv is not None and nv != ov:
            bits.append("%s 变更" % f)
    return "，".join(bits) or "元数据更新"


def change_key(kind, v):
    """变化项的稳定去重键（kind: add/del/push/meta）。"""
    key = "%s/%s" % (v["platform"], v["full_name"])
    if kind == "push":
        return "push:%s@%s" % (key, v.get("pushed_at") or "")
    if kind == "add":
        return "add:%s" % key
    if kind == "del":
        return "del:%s" % key
    return "meta:%s@%s" % (key, v.get("pushed_at") or v.get("updated_at") or "")


def filter_new(items, kind, published):
    out = []
    for v in items:
        if change_key(kind, v) not in published:
            out.append(v)
    return out


def load_history():
    if os.path.exists(HISTORY):
        try:
            return json.load(open(HISTORY, encoding="utf-8"))
        except Exception:
            return {"items": []}
    return {"items": []}


def published_keys(h):
    keys = set()
    for it in h.get("items", []):
        keys.update(it.get("changes") or [])
    return keys


def mark_published():
    """发布成功后调用：把 run_status.json 中的 change_keys 记入发布历史。"""
    if not os.path.exists(STATUS):
        print("找不到 run_status.json", file=sys.stderr)
        return 1
    st = json.load(open(STATUS, encoding="utf-8"))
    keys = st.get("change_keys") or []
    if not keys:
        print("run_status.json 没有待记录的变化键")
        return 1
    h = load_history()
    body = ""
    bp = st.get("body")
    if bp and os.path.exists(bp):
        body = open(bp, encoding="utf-8").read()
    h["items"].append({"date": st.get("run_at"), "title": st.get("record_title"),
                       "changes": keys, "body": body})
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=1)
    print("已把 %d 条变化键记入 publish_history.json（当前共 %d 条发布记录）"
          % (len(keys), len(h["items"])))
    return 0


# ---------------------------------------------------------------- 正文
def fmt_short(name, n=26):
    return name if len(name) <= n else name[: n - 1] + "…"


def check_feedback():
    """邮件反馈系统健康检查：GET 首页，200 且含表单标记即在线（不写任何数据）。"""
    try:
        html = http_get("https://feedback.mclhz.de5.net/", timeout=15)
        if "意见反馈" in html or "api/feedback" in html:
            return "在线"
        return "在线（内容异常）"
    except Exception as e:
        return "离线（%s）" % type(e).__name__


def _esc(s):
    """正文 HTML 转义（防注入与标签破坏）。"""
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_summary(added, removed, pushed, meta, totals, src, published_note, feedback=None):
    # 正文支持 HTML 富文本渲染（2026-10-06 已实测：h3/p/b/i/u/font/ul/li/table/th/td/
    # tr/blockquote/hr/code/pre/a 及行内 style 全部渲染正常）。此处生成 HTML 版骨架，
    # 发布前 AI 可在 500~1000 字范围内按契约②丰富并保持 HTML 排版。
    L = []
    total = len(added) + len(removed) + len(pushed) + len(meta)
    L.append("<h3>GitHub / Gitee 仓库动态 · %s</h3>" % TODAY)
    L.append("<p>本次 <b>%d</b> 项新变化（新增 %d / 移除 %d / 推送更新 %d / 其他 %d）%s。</p>"
             % (total, len(added), len(removed), len(pushed), len(meta),
                ("；" + _esc(published_note)) if published_note else ""))
    ul = []
    for v in added[:8]:
        desc = (v.get("description") or "").strip()
        if len(desc) > 30:
            desc = desc[:30] + "…"
        ul.append("<li><b>新增</b>：%s（%s；创建于 %s）</li>" % (
            _esc(v["full_name"]), _esc(desc or (v.get("language") or "无语言")),
            _esc(((v.get("created_at") or "")[:10] or "—").replace("-", ".")[5:])))
    if len(added) > 8:
        ul.append("<li>其余新增 %d 项略…（详见配图）</li>" % (len(added) - 8))
    for v in removed:
        ul.append("<li><b>移除</b>：%s（仓库已删除或设为私有）</li>" % _esc(v["full_name"]))
    for v in pushed[:8]:
        cm = v.get("_commit") or ""
        cm_short = cm[:22] + "…" if len(cm) > 22 else cm
        fs = v.get("_file_stat") or ""
        ul.append("<li><b>推送更新</b>：%s（最新提交「%s」%s）</li>" % (
            _esc(v["full_name"]), _esc(cm_short or "获取失败"),
            ("；%s" % _esc(fs)) if fs else ""))
    for v in meta[:8]:
        ul.append("<li><b>其他变更</b>：%s（%s）</li>" % (
            _esc(v["full_name"]), _esc((v.get("_detail") or "元数据更新")[:36])))
    if len(pushed) + len(meta) > 8:
        ul.append("<li>其余 %d 项略…（详见配图）</li>" % (len(pushed) + len(meta) - 8))
    if ul:
        L.append("<ul>")
        L.extend(ul)
        L.append("</ul>")
    L.append("<p>平台合计：GitHub %d / Gitee %d · Star %d · Fork %d%s</p>"
             % (totals["github"], totals["gitee"], totals["stars"], totals["forks"],
                ("<br>主要语言：%s" % _esc("、".join(totals["langs"][:5]))) if totals["langs"] else ""))
    if feedback:
        L.append("<p>反馈系统 feedback.mclhz.de5.net：%s</p>" % _esc(feedback))
    L.append('<p style="color:#6b7280">（完整流程与变更详情详见配图）</p>')
    return "\n".join(L)


# ---------------------------------------------------------------- 图表
def _wrap(text, width):
    lines = []
    while len(text) > width:
        cut = text.rfind(" ", 0, width)
        cut = cut if cut > 0 else width
        lines.append(text[:cut])
        text = text[cut:].lstrip()
    lines.append(text)
    return lines


def _setup_plot_font():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Zen Hei", "SimHei"):
        try:
            font_manager.findfont(f, fallback_to_default=False)
            plt.rcParams["font.sans-serif"] = [f, "DejaVu Sans"]
            break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False
    return plt


def make_lang_pie(merged, path):
    """语言分布饼图（脚本固定生成，数据与 diff 无关）。"""
    plt = _setup_plot_font()
    C = ["#2F80ED", "#27AE60", "#F2994A", "#EB5757", "#56CCF2",
         "#9B51E0", "#6FCF97", "#F2C94C", "#828282"]
    lang = {}
    for r in merged:
        l = (r.get("language") or "其他")
        lang[l] = lang.get(l, 0) + 1
    items = sorted(lang.items(), key=lambda x: -x[1])
    if len(items) > 8:
        top, rest = items[:8], sum(v for _, v in items[8:])
        items = top + [("其他", rest)]
    fig, ax = plt.subplots(figsize=(10.0, 8.0), dpi=150, constrained_layout=True)
    ax.pie([v for _, v in items], labels=["%s %d" % (k, v) for k, v in items],
           colors=C[: len(items)], startangle=90, counterclock=False,
           autopct="%1.0f%%", pctdistance=0.78, textprops={"fontsize": 11})
    ax.set_title("仓库语言分布（mc-lhz × mc_lhz · %d 个仓库）" % len(merged),
                 fontsize=14, fontweight="bold")
    fig.savefig(path, format="png")
    plt.close(fig)


def make_overview(merged, changed_count, path):
    """仓库贡献概览 2×2 报表（回退版）：语言分布 / 近14天活跃 / Star Top / 概览。"""
    plt = _setup_plot_font()
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.2), dpi=150,
                             constrained_layout=True)
    C = ["#2F80ED", "#27AE60", "#F2994A", "#EB5757", "#56CCF2",
         "#9B51E0", "#6FCF97", "#F2C94C", "#828282"]
    # 左上：语言分布（按仓库数）
    lang = {}
    for r in merged:
        l = (r.get("language") or "其他")
        lang[l] = lang.get(l, 0) + 1
    items = sorted(lang.items(), key=lambda x: -x[1])
    if len(items) > 8:
        top, rest = items[:8], sum(v for _, v in items[8:])
        items = top + [("其他", rest)]
    ax = axes[0][0]
    # 用横向条形替代饼图：仓库数高度集中（最大类占 90%+）时饼图小扇区标签会互相压字，
    # 条形图可直接标数值，且标签永不重叠（2026-11-30 修复）。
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
    # 右上：近 14 天活跃仓库 Top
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
            approx = 1 if r.get("_push_approx") else 0
            act.append((r["full_name"], days, approx))
    act.sort(key=lambda x: x[1])
    if act:
        # act 按距今天数升序 → 取前 8 个即「最近推送」的仓库；
        # 此前误取 act[-8:]（最旧 8 个），导致新推送仓库永不显示
        # （2026-10-15 修复）。
        names = [fmt_short(n + ("*" if a else ""), 18) for n, _, a in act[:8]][::-1]
        vals = [round(d, 2) for _, d, _ in act[:8]][::-1]
        y = list(range(len(names)))
        ax.barh(y, vals, color="#2F80ED")
        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=9)
        ax.set_xlabel("距今天数（0=最近推送）", fontsize=9)
        ax.set_title("近 14 天活跃仓库 Top", fontsize=12, fontweight="bold")
        if any(a for _, _, a in act):
            ax.text(0.98, 0.02, "* 时间为网页最近更新近似值",
                    ha="right", va="bottom", fontsize=7, color="#6b7280",
                    transform=ax.transAxes)
    else:
        ax.text(0.5, 0.5, "近 14 天无推送", ha="center", va="center")
        ax.set_title("近 14 天活跃仓库 Top", fontsize=12, fontweight="bold")
    # 左下：Star Top（两平台合并）
    ax = axes[1][0]
    star = [r for r in sorted(merged, key=lambda r: -(r.get("stars") or 0))[:5]
            if r.get("stars")]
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
        ax.set_title("Star Top（两平台合并）", fontsize=12, fontweight="bold")
    # 右下：概览
    ax = axes[1][1]
    ax.axis("off")
    g = sum(1 for r in merged if r.get("platform") == "github")
    gi = len(merged) - g
    langs = "、".join(k for k, _ in items[:3])
    txt = ("总仓库：%d 个\n· GitHub（mc-lhz）：%d\n· Gitee（mc_lhz）：%d\n"
           "总Star：%d  总Fork：%d\n本次变化：%d 项\n主要语言：%s"
           % (len(merged), g, gi,
              sum(r.get("stars") or 0 for r in merged),
              sum(r.get("forks") or 0 for r in merged),
              changed_count, langs))
    ax.text(0.06, 0.95, txt, va="top", ha="left", fontsize=13, linespacing=1.8)
    ax.set_title("概览", fontsize=12, fontweight="bold")
    fig.suptitle("mc-lhz（GitHub）× mc_lhz（Gitee）· 仓库贡献概览 · %s" % TODAY,
                 fontsize=15, fontweight="bold")
    fig.savefig(path, format="png")
    plt.close(fig)


def make_repo_card(changed, path):
    """仓库详情图：本次变更仓库信息卡（按原脚本方式生成，发布时放最后一张）。

    changed: 变更仓库对象列表（须含 full_name、_change_type，推送更新另含 _commit/_diff）。
    画布高度按内容行数自适应，避免底部截断；每仓库文件清单最多列 8 个。
    """
    plt = _setup_plot_font()
    L = []
    for v in changed:
        L.append("■ %s（%s）" % (v["full_name"], v.get("_change_type", "其他变更")))
        cm = v.get("_commit") or ""
        if cm:
            L.append("  最新提交：%s" % cm)
        df = v.get("_diff")
        if df:
            L.append("  变更 %d 个文件（+%d/−%d）：" % (len(df["files"]), df["add"], df["del"]))
            for f in df["files"][:8]:
                L.append("    · %s" % f)
            if len(df["files"]) > 8:
                L.append("    · …其余 %d 个文件" % (len(df["files"]) - 8))
        else:
            det = v.get("_detail") or ""
            if det:
                L.append("  %s" % det)
    if not L:
        L.append("（本次无仓库级变更）")
    # 动态高度：每行约 0.34 英寸（fontsize 11 · linespacing 1.5），留标题与边距
    rows = len(L)
    height = max(6.5, 0.34 * rows + 1.2)
    fig, ax = plt.subplots(figsize=(10.0, height), dpi=150, constrained_layout=True)
    ax.axis("off")
    ax.text(0.03, 0.99, "\n".join(L), va="top", ha="left",
            fontsize=11, linespacing=1.5)
    ax.set_title("本次变更仓库详情 · %s" % TODAY, fontsize=14, fontweight="bold")
    fig.savefig(path, format="png")
    plt.close(fig)


# ---------------------------------------------------------------- 主流程
def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--alert":
        # 外部失败告警入口：repo_monitor.py --alert "<标题>" "<正文>"
        if len(sys.argv) < 4:
            print("用法: repo_monitor.py --alert <标题> <正文>", file=sys.stderr)
            return 5
        ok = alert_feedback(sys.argv[2], sys.argv[3])
        log_run(6 if not ok else 0, "ALERT %s" % sys.argv[2])
        return 0 if ok else 6
    if len(sys.argv) > 1 and sys.argv[1] == "--mark-published":
        rc = mark_published()
        log_run(rc, "mark-published")
        return rc

    gh_fail = gi_fail = None
    gh, gh_src = {}, "api"
    try:
        gh, gh_src = fetch_github()
    except Exception as e:
        gh_fail = str(e)[:200]
    try:
        gi = fetch_gitee()
    except Exception as e:
        gi_fail = str(e)[:200]

    if gh_fail and gi_fail:
        err = "GitHub: %s | Gitee: %s" % (gh_fail, gi_fail)
        st = {"run_at": TODAY, "ok": False, "error": err}
        with open(STATUS, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
        print("拉取失败:", err)
        log_run(2, "拉取失败 %s" % err)
        alert_feedback("【591iq每日监控】拉取失败（%s）" % TODAY, err)
        return 2

    # 部分平台失败（2026-12-21 起）：只要有一个平台拉到，就继续流程；
    # 失败平台的仓库原样沿用上一期基线 → 不误判「移除」，其变化留到下次成功拉取补记。
    partial = None
    if gh_fail or gi_fail:
        _old = {}
        if os.path.exists(SNAP):
            try:
                _old = json.load(open(SNAP, encoding="utf-8")).get("repos", {})
            except Exception:
                _old = {}
        if gh_fail:
            gh = {k: v for k, v in _old.items() if k.startswith("github/")}
            partial = {"github_error": gh_fail, "gitee_error": None,
                       "stale": "github", "stale_count": len(gh)}
        else:
            gi = {k: v for k, v in _old.items() if k.startswith("gitee/")}
            partial = {"github_error": None, "gitee_error": gi_fail,
                       "stale": "gitee", "stale_count": len(gi)}
        print("部分平台拉取失败（%s 基线沿用上期 %d 个仓库）GitHub=%s | Gitee=%s"
              % (partial["stale"], partial["stale_count"], gh_fail, gi_fail), flush=True)

    fb = check_feedback()

    merged = list(gh.values()) + list(gi.values())
    totals = {
        "github": len(gh), "gitee": len(gi),
        "stars": sum(r.get("stars") or 0 for r in merged),
        "forks": sum(r.get("forks") or 0 for r in merged),
        "langs": _top_langs(merged),
    }

    old = {}
    if os.path.exists(SNAP):
        try:
            old = json.load(open(SNAP, encoding="utf-8")).get("repos", {})
        except Exception:
            old = {}

    all_data = {k: v for k, v in list(gh.items()) + list(gi.items())}
    added, removed, pushed, meta = diff(old, all_data)
    is_first = not old
    changed_all = len(added) + len(removed) + len(pushed) + len(meta)

    # —— 发布契约：读取已发布历史，只保留未发布过的新变化 ——
    h = load_history()
    pub = published_keys(h)
    new_added = filter_new(added, "add", pub)
    new_removed = filter_new(removed, "del", pub)
    new_pushed = filter_new(pushed, "push", pub)
    new_meta = filter_new(meta, "meta", pub)
    skipped = changed_all - (len(new_added) + len(new_removed) +
                             len(new_pushed) + len(new_meta))

    # 具体内容：推送更新取最新提交信息 + 代码 diff（供 AI 深度分析）
    diff_dir = os.path.join(BASE, "diffs")
    diff_files = []
    for v in new_pushed:
        df = fetch_commit_diffs(v)
        if df:
            v["_diff"] = df
            v["_commit"] = df.get("latest") or ""
            v["_file_stat"] = "%d 个文件 +%d/−%d%s" % (
                len(df["files"]), df["add"], df["del"],
                "（截断）" if df["truncated"] else "")
            safe = v["full_name"].replace("/", "_")
            p = os.path.join(diff_dir, "%s_%s.diff" % (TODAY.replace("-", ""), safe))
            os.makedirs(diff_dir, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write("仓库: %s\n最近提交: %s\n文件数: %d（+%d/−%d）%s\n\n%s\n" % (
                    v["full_name"], v.get("_commit") or "",
                    len(df["files"]), df["add"], df["del"],
                    "（截断）" if df["truncated"] else "",
                    df["diff_text"]))
            diff_files.append(p)
        else:
            v["_commit"] = enrich_commit(v)   # diff 抓取失败时仅取提交信息（一次列表调用）
            v["_file_stat"] = ""

    # 保存快照时剥离 _detail/_commit/_diff 等临时键，避免降级期数据与脏标记入库
    new_snap = {"saved_at": datetime.datetime.now().astimezone()
                .isoformat(timespec="seconds"),
                "repos": {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")}
                          for k, v in all_data.items()}}
    with open(SNAP, "w", encoding="utf-8") as f:
        json.dump(new_snap, f, ensure_ascii=False, indent=1)

    new_total = len(new_added) + len(new_removed) + len(new_pushed) + len(new_meta)
    if new_total == 0:
        note = ("无变化" if changed_all == 0 else
                "无新的未发布变化（已排除此前发布过的 %d 项）" % skipped)
        st = {"run_at": TODAY, "ok": True, "changes": False,
              "changed_count": 0, "skipped_published": skipped,
              "first_run": is_first,
              "charts": None, "body": None, "record_title": None,
              "change_keys": [], "pending": False, "diff_files": [],
              "detail_items": [],
              "totals": totals, "source": gh_src, "feedback": fb,
              "partial": partial}
        with open(STATUS, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
        print("%s（GitHub %d / Gitee %d，来源 %s）" % (note, len(gh), len(gi), gh_src))
        log_run(1, "%s（来源 %s%s）" % (note, gh_src,
                  "，部分失败 " + partial["stale"] if partial else ""))
        return 1

    published_note = ("已排除此前发布过的 %d 项" % skipped) if skipped else ""
    summary = build_summary(new_added, new_removed, new_pushed, new_meta,
                            totals, gh_src, published_note, fb)
    body_path = os.path.join(BASE, "record_body.txt")
    with open(body_path, "w", encoding="utf-8") as f:
        f.write(summary)

    detail_items = []
    for v in new_added:
        desc = (v.get("description") or "").strip()
        detail_items.append({"type": "新增", "name": v["full_name"],
                             "detail": "%s%s%s" % (
                                 v.get("language") or "无语言",
                                 "，" + desc if desc else "",
                                 "，创建于 %s" % (v.get("created_at") or "")[:10]
                                 if v.get("created_at") else "")})
    for v in new_removed:
        detail_items.append({"type": "移除", "name": v["full_name"],
                             "detail": "仓库已删除或设为私有"})
    for v in new_pushed:
        fs = v.get("_file_stat") or ""
        detail_items.append({"type": "推送更新", "name": v["full_name"],
                             "detail": "最新提交「%s」（%s）%s" % (
                                 v.get("_commit") or "获取失败",
                                 (v.get("pushed_at") or "")[:10],
                                 ("；变更 " + fs) if fs else "")})
    for v in new_meta:
        detail_items.append({"type": "其他变更", "name": v["full_name"],
                             "detail": v.get("_detail") or "元数据更新"})

    # 仓库详情图所需信息：给每个变更仓库标注类型
    for v in new_added:
        v["_change_type"] = "新增"
    for v in new_removed:
        v["_change_type"] = "移除"
    for v in new_pushed:
        v["_change_type"] = "推送更新"
    for v in new_meta:
        v["_change_type"] = "其他变更"

    # 固定图（脚本生成）：2×2 仓库贡献概览报表 + 本次变更仓库详情长图（变更长图，自适应高度）
    # 变更流程图（重点）由发布阶段 AI 通读 diff 后按功能/仓库拆分定制生成。
    ov_path = os.path.join(BASE, "chart_overview_%s.png" % TODAY.replace("-", ""))
    repo_path = os.path.join(BASE, "chart_repo_%s.png" % TODAY.replace("-", ""))
    try:
        make_overview(merged, new_total, ov_path)
        make_repo_card(new_pushed + new_added + new_removed + new_meta, repo_path)
    except Exception as e:
        print("固定图生成失败:", e)
        log_run(3, "固定图生成失败 %s" % e)
        alert_feedback("【591iq每日监控】图表生成失败（%s）" % TODAY,
                       "固定图生成失败: %s" % e)
        return 3

    title = "GitHub/Gitee 仓库更新总结（%s）" % TODAY
    change_keys = ([change_key("add", v) for v in new_added] +
                   [change_key("del", v) for v in new_removed] +
                   [change_key("push", v) for v in new_pushed] +
                   [change_key("meta", v) for v in new_meta])
    st = {"run_at": TODAY, "ok": True, "changes": True,
          "changed_count": new_total, "skipped_published": skipped,
          "first_run": is_first,
          "charts": {"overview": ov_path, "repo": repo_path},
          "body": body_path, "record_title": title,
          "change_keys": change_keys, "pending": True,
          "diff_files": diff_files, "detail_items": detail_items,
          "totals": totals, "source": gh_src, "feedback": fb,
          "partial": partial}
    with open(STATUS, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    # 生成结构化 diff 摘要（P0-2），供发布阶段 AI 优先读取（diff_summarize 会把
    # 摘要路径写入 run_status.json 的 diff_summaries 字段）
    if diff_files:
        try:
            import subprocess as _sp
            _sp.run([sys.executable, os.path.join(BASE, "diff_summarize.py"),
                     "--date", TODAY.replace("-", "")],
                    capture_output=True, timeout=90)
        except Exception as e:
            print("diff 摘要生成失败（不影响发布）: %s" % e)
    print("有 %d 项新的未发布变化 → 正文: %s\n概览报表: %s\n变更长图: %s" %
          (new_total, body_path, ov_path, repo_path))
    if skipped:
        print("（已排除此前发布过的 %d 项）" % skipped)
    print("---- 正文预览 ----")
    print(summary)
    log_run(0, "%d 项新变化（来源 %s，diff %d 份，反馈 %s%s）"
            % (new_total, gh_src, len(diff_files), fb,
               "；" + partial["stale"] + " 沿用上期基线（" +
               (partial.get("gitee_error") or partial.get("github_error") or "")[:60] + "）"
               if partial else ""))
    return 0


def _top_langs(merged):
    lang = {}
    for r in merged:
        l = (r.get("language") or "其他")
        lang[l] = lang.get(l, 0) + 1
    return [k for k, _ in sorted(lang.items(), key=lambda x: -x[1])]


if __name__ == "__main__":
    sys.exit(main())
