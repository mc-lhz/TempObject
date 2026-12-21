#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""根据 AI 设计的流程图结构（JSON spec）或 DOT 源码渲染 PNG。

用法:
  python3 flow_chart.py --spec spec.json -o out.png
  python3 flow_chart.py --dot file.dot -o out.png

spec.json 结构:
{
  "title": "新增「自动化记录测试」功能流程图",   # 图顶标题（可选）
  "rankdir": "TB",        # TB/BT/LR/RL
  "nodes": [
    {"id": "start", "label": "开始：Gitee 推送提交", "shape": "ellipse", "color": "#27AE60", "style": "filled", "fontcolor": "white"}
  ],
  "edges": [ {"from": "start", "to": "check", "label": "提交 a514800"} ],
  "note": "底部说明文字（可选）"
}

shape: ellipse / box / diamond / parallelogram / hexagon / note
退出码: 0 成功 / 1 参数错误或渲染失败
"""
import json
import subprocess
import sys
import os

FONT = "Noto Sans CJK SC"
DEFAULTS = {
    "ellipse": {"shape": "ellipse", "style": "filled", "color": "#2F80ED", "fontcolor": "white"},
    "box": {"shape": "box", "style": "filled,rounded", "color": "#EBF1FB", "fontcolor": "#1A1A2E"},
    "diamond": {"shape": "diamond", "style": "filled", "color": "#F2994A", "fontcolor": "white"},
    "hexagon": {"shape": "hexagon", "style": "filled", "color": "#27AE60", "fontcolor": "white"},
    "note": {"shape": "note", "style": "filled", "color": "#FFF3D6", "fontcolor": "#1A1A2E"},
}


def build_dot(spec):
    L = []
    title = spec.get("title")
    if title:
        L.append('label="%s"; labelloc=t; fontname="%s"; fontsize=24;' % (title, FONT))
    rankdir = spec.get("rankdir", "TB")
    L.append('rankdir=%s;' % rankdir)
    L.append('node [fontname="%s" fontsize=14 penwidth=1.2];' % FONT)
    L.append('edge [fontname="%s" fontsize=12 color="#555555" arrowsize=0.8];' % FONT)
    L.append('graph [fontname="%s" splines=ortho nodesep=0.5 ranksep=0.55];' % FONT)
    for n in spec.get("nodes", []):
        nid = n["id"]
        label = n.get("label", nid).replace('"', '\\"')
        shape = n.get("shape", "box")
        d = dict(DEFAULTS.get(shape, DEFAULTS["box"]))
        d.update({k: v for k, v in n.items() if k in
                  ("shape", "style", "color", "fontcolor", "fontsize", "peripheries")})
        attrs = 'label="%s" ' % label + " ".join('%s="%s"' % (k, v) for k, v in d.items())
        L.append('"%s" [%s];' % (nid, attrs))
    for e in spec.get("edges", []):
        label = (e.get("label") or "").replace('"', '\\"')
        if label:
            L.append('"%s" -> "%s" [label="%s"];' % (e["from"], e["to"], label))
        else:
            L.append('"%s" -> "%s";' % (e["from"], e["to"]))
    note = spec.get("note")
    if note:
        L.append('_note [label="%s" shape=note style="filled,rounded" fillcolor="#F5F7FA" '
                 'fontcolor="#555555" fontsize=11];' % note.replace('"', '\\"'))
    return "digraph G {\n" + "\n".join(L) + "\n}"


def render(dot_text, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    p = subprocess.run(["dot", "-Tpng", "-Gdpi=150", "-Gpad=0.6,0.8"],
                       input=dot_text.encode("utf-8"),
                       capture_output=True)
    if p.returncode != 0:
        print("dot 渲染失败:", p.stderr.decode("utf-8", "replace")[:500])
        return False
    with open(out, "wb") as f:
        f.write(p.stdout)
    return True


def main():
    args = sys.argv[1:]
    out = None
    src = None
    if "--spec" in args:
        src = ("spec", args[args.index("--spec") + 1])
    elif "--dot" in args:
        src = ("dot", args[args.index("--dot") + 1])
    if "-o" in args:
        out = args[args.index("-o") + 1]
    if not src or not out:
        print("用法: flow_chart.py --spec <spec.json> -o <out.png> | --dot <file.dot> -o <out.png>")
        return 1
    try:
        if src[0] == "spec":
            spec = json.load(open(src[1], encoding="utf-8"))
            if not spec.get("nodes"):
                print("spec 缺少 nodes")
                return 1
            dot_text = build_dot(spec)
        else:
            dot_text = open(src[1], encoding="utf-8").read()
        if render(dot_text, out):
            print("流程图已生成: %s" % out)
            return 0
        return 1
    except Exception as e:
        print("flow_chart 出错:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
