#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精美「代码变更分析信息图」渲染器 v2（两栏布局）：HTML 模板 + chromium 截图 → PNG。

用法:
  python3 info_card_template.py --spec spec.json -o out.png

spec.json 结构:
{
  "repo": "mc-lhz/AIAgent",
  "commit": "39ba8bd · mc-lhz",
  "date": "2026-10-04",
  "title": "Anthropic→OpenAI 协议转换增强（工具调用支持）",
  "subtitle": "变更分析 · ChatProtocol.py",
  "badges": [["变更文件", "1"], ["新增行", "+62"], ["删除行", "−7"], ["语言", "Python"]],
  "flow_title": "变更逻辑",
  "flows": [
    {"icon": "in", "title": "入口", "desc": "…", "color": "blue"}
  ],
  "chart": {"title": "变更规模", "add": 62, "del": 7, "unit": "行"},
  "highlights": ["…"],
  "files": [["Opencode/ChatProtocol.py", "+62/−7", "协议转换核心逻辑"]],
  "note": "…"
}
files 每项为 [文件名, 增删文本(如 +62/−7), 说明]；chart 可选。
"""
import json
import subprocess
import sys
import os

FONT_STACK = '"PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif'
MONO = "ui-monospace,Consolas,Menlo,monospace"
BLUE = "#4DA3FF"
GREEN = "#34D399"
AMBER = "#FBBF24"
RED = "#F87171"
CARD = "#111A2E"
BORDER = "rgba(255,255,255,0.08)"

ICON_DOTS = {
    "in": '<svg width="16" height="16" viewBox="0 0 14 14"><circle cx="7" cy="7" r="6" fill="currentColor" opacity="0.9"/><path d="M4 7l2 2 4-4" stroke="#0B1220" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "split": '<svg width="16" height="16" viewBox="0 0 14 14"><path d="M3 3h3l2 2h3" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/><path d="M3 11h3l2-2h3" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/><circle cx="2.2" cy="7" r="1.1" fill="currentColor"/></svg>',
    "tool": '<svg width="16" height="16" viewBox="0 0 14 14"><path d="M7 1l5 2v4c0 3-2 5-5 6-3-1-5-3-5-6V3z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/><path d="M5 7l1.5 1.5L9.5 5" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "result": '<svg width="16" height="16" viewBox="0 0 14 14"><rect x="2" y="2" width="10" height="10" rx="2" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M4.5 7l1.8 1.8L10 5.2" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "out": '<svg width="16" height="16" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5.4" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M7 4v3l2 1.5" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/></svg>',
    "doc": '<svg width="15" height="15" viewBox="0 0 14 14"><path d="M3 1.5h5l3 3v8H3z" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linejoin="round"/><path d="M8 1.5V5h3" stroke="currentColor" stroke-width="1.3" fill="none" stroke-linejoin="round"/></svg>',
}


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def parse_add_del(text):
    """从 '+62/−7' / '+62/-7' 解析 (add, del)。"""
    import re
    m = re.search(r"\+(\d+)\s*[−/-]\s*(\d+)", str(text or ""))
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def build_html(spec):
    C = []
    repo = esc(spec["repo"])
    commit = esc(spec["commit"])
    date = esc(spec["date"])
    title = esc(spec["title"])
    badges = spec.get("badges") or []
    flows = spec.get("flows") or []
    highlights = spec.get("highlights") or []
    files = spec.get("files") or []
    chart = spec.get("chart") or {}
    note = esc(spec.get("note") or "")

    C.append(f'''
<div style="background:linear-gradient(135deg,#0B1220 0%,#0E1A33 55%,#13234A 100%);min-height:100vh;padding:40px 52px;font-family:{FONT_STACK};color:#E6EDF7;">
  <div style="max-width:1396px;margin:0 auto;">
    <!-- 头部 -->
    <div style="display:flex;align-items:flex-end;justify-content:space-between;margin-bottom:26px;">
      <div>
        <div style="font-size:13px;letter-spacing:2px;color:#7C93B8;margin-bottom:8px;">代码变更分析 · CODE CHANGE ANALYSIS</div>
        <div style="font-size:33px;font-weight:800;color:#FFFFFF;line-height:1.2;">{repo}</div>
        <div style="font-size:16.5px;color:#A9BFDD;margin-top:6px;">{title}</div>
      </div>
      <div style="text-align:right;">
        <div style="display:inline-block;background:rgba(77,163,255,0.14);border:1px solid rgba(77,163,255,0.45);color:#8FC1FF;border-radius:999px;padding:7px 18px;font-size:14px;font-weight:700;letter-spacing:0.5px;">{commit}</div>
        <div style="margin-top:10px;font-size:13px;color:#7C93B8;">{date}</div>
      </div>
    </div>
    <div style="height:1px;background:linear-gradient(90deg,rgba(77,163,255,0.55),rgba(255,255,255,0.05) 60%,transparent);margin-bottom:24px;"></div>
''')

    # 数据徽章（横贯）
    if badges:
        C.append('<div style="display:flex;gap:16px;margin-bottom:26px;">')
        for b in badges:
            label, val = esc(b[0]), esc(b[1])
            accent = "#34D399" if val.startswith("+") else ("#F87171" if val.startswith("−") or val.startswith("-") else "#4DA3FF")
            C.append(f'''<div style="flex:1;background:{CARD};border:1px solid {BORDER};border-radius:16px;padding:14px 20px;display:flex;flex-direction:column;gap:3px;">
              <div style="font-size:12px;color:#7C93B8;letter-spacing:1px;">{label}</div>
              <div style="font-size:29px;font-weight:800;color:{accent};">{val}</div>
            </div>''')
        C.append('</div>')

    # ===== 两栏主体 =====
    C.append('<div style="display:flex;gap:22px;align-items:stretch;">')

    # ---- 左栏：变更逻辑流程 ----
    if flows:
        C.append(f'''<div style="flex:1.1;background:{CARD};border:1px solid {BORDER};border-radius:20px;padding:24px 26px;">
          <div style="font-size:16px;font-weight:700;color:#FFFFFF;margin-bottom:18px;display:flex;align-items:center;gap:10px;">
            <span style="width:8px;height:20px;border-radius:4px;background:linear-gradient(180deg,#4DA3FF,#34D399);display:inline-block;"></span>
            {esc(spec.get("flow_title") or "变更逻辑")}
          </div>''')
        for i, f in enumerate(flows):
            color = {"blue": BLUE, "green": GREEN, "amber": AMBER, "red": RED}.get(f.get("color", "blue"), BLUE)
            icon = ICON_DOTS.get(f.get("icon"), ICON_DOTS["in"])
            arrow = '' if i == len(flows) - 1 else f'''<div style="display:flex;justify-content:center;padding:5px 0;color:{color};">
              <svg width="17" height="13" viewBox="0 0 18 14"><path d="M1 7h14M11 2l5 5-5 5" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'''
            C.append(f'''<div style="background:rgba(255,255,255,0.035);border:1px solid {BORDER};border-left:4px solid {color};border-radius:13px;padding:13px 18px;display:flex;align-items:center;gap:14px;">
              <span style="width:38px;height:38px;border-radius:11px;background:{color}22;color:{color};display:flex;align-items:center;justify-content:center;flex-shrink:0;">{icon}</span>
              <div>
                <div style="font-size:15.5px;font-weight:700;color:#FFFFFF;">{esc(f.get("title", ""))}</div>
                <div style="font-size:13px;color:#9FB4D4;margin-top:2px;line-height:1.5;">{esc(f.get("desc", ""))}</div>
              </div>
              <div style="margin-left:auto;font-size:12.5px;color:#5B7194;font-weight:700;">{i + 1:02d}</div>
            </div>{arrow}''')
        C.append('</div>')

    # ---- 右栏：图表 + 要点 + 文件 ----
    C.append('<div style="flex:1;display:flex;flex-direction:column;gap:22px;">')

    # 图表：变更规模（新增/删除条形）
    add_n = chart.get("add")
    del_n = chart.get("del")
    if add_n is not None or del_n is not None:
        unit = esc(chart.get("unit") or "行")
        add_n = int(add_n or 0)
        del_n = int(del_n or 0)
        mx = max(add_n, del_n, 1)
        add_w = max(8, int(add_n / mx * 100))
        del_w = max(8, int(del_n / mx * 100))
        C.append(f'''<div style="background:{CARD};border:1px solid {BORDER};border-radius:20px;padding:22px 26px;">
          <div style="font-size:16px;font-weight:700;color:#FFFFFF;margin-bottom:16px;display:flex;align-items:center;gap:10px;">
            <span style="width:8px;height:20px;border-radius:4px;background:linear-gradient(180deg,#34D399,#F87171);display:inline-block;"></span>
            {esc(chart.get("title") or "变更规模")}
          </div>
          <div style="display:flex;flex-direction:column;gap:14px;">
            <div>
              <div style="display:flex;justify-content:space-between;font-size:13px;color:#9FB4D4;margin-bottom:6px;"><span>新增</span><span style="font-weight:700;color:{GREEN};">+{add_n} {unit}</span></div>
              <div style="height:14px;background:rgba(255,255,255,0.06);border-radius:7px;overflow:hidden;"><div style="width:{add_w}%;height:100%;background:linear-gradient(90deg,#10B981,#34D399);border-radius:7px;"></div></div>
            </div>
            <div>
              <div style="display:flex;justify-content:space-between;font-size:13px;color:#9FB4D4;margin-bottom:6px;"><span>删除</span><span style="font-weight:700;color:{RED};">−{del_n} {unit}</span></div>
              <div style="height:14px;background:rgba(255,255,255,0.06);border-radius:7px;overflow:hidden;"><div style="width:{del_w}%;height:100%;background:linear-gradient(90deg,#EF4444,#F87171);border-radius:7px;"></div></div>
            </div>
          </div>
        </div>''')

    # 关键要点
    if highlights:
        C.append(f'''<div style="background:{CARD};border:1px solid {BORDER};border-radius:20px;padding:22px 26px;">
          <div style="font-size:16px;font-weight:700;color:#FFFFFF;margin-bottom:14px;display:flex;align-items:center;gap:10px;">
            <span style="width:8px;height:20px;border-radius:4px;background:linear-gradient(180deg,#FBBF24,#F87171);display:inline-block;"></span>
            关键要点
          </div>''')
        for h in highlights:
            C.append(f'''<div style="display:flex;gap:11px;align-items:flex-start;padding:8px 0;">
              <span style="width:17px;height:17px;border-radius:50%;background:#34D39922;color:#34D399;display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:1px;">
                <svg width="9" height="9" viewBox="0 0 14 14"><path d="M3 7l2.5 2.5L11 4" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
              <div style="font-size:14px;color:#D4E0F2;line-height:1.55;">{esc(h)}</div>
            </div>''')
        C.append('</div>')

    # 变更文件
    if files:
        C.append(f'''<div style="background:{CARD};border:1px solid {BORDER};border-radius:20px;padding:22px 26px;">
          <div style="font-size:16px;font-weight:700;color:#FFFFFF;margin-bottom:14px;display:flex;align-items:center;gap:10px;">
            <span style="width:8px;height:20px;border-radius:4px;background:linear-gradient(180deg,#4DA3FF,#34D399);display:inline-block;"></span>
            变更文件
          </div>''')
        for item in files:
            fn = esc(item[0])
            stat = esc(item[1]) if len(item) > 1 else ""
            desc = esc(item[2]) if len(item) > 2 else ""
            add_del = parse_add_del(stat)
            stat_color = "#7C93B8"
            if add_del:
                a, d = add_del
                stat_color = GREEN if a >= d else RED
            C.append(f'''<div style="background:rgba(255,255,255,0.03);border:1px solid {BORDER};border-radius:12px;padding:12px 16px;margin-bottom:10px;">
              <div style="display:flex;align-items:center;gap:12px;">
                <span style="color:#8FC1FF;display:flex;align-items:center;">{ICON_DOTS["doc"]}</span>
                <span style="font-family:{MONO};font-size:14px;color:#E6EDF7;font-weight:600;">{fn}</span>
                <span style="margin-left:auto;font-size:12.5px;font-weight:700;color:{stat_color};font-family:{MONO};">{stat}</span>
              </div>
              {f'<div style="margin:6px 0 0 28px;font-size:12.5px;color:#7C93B8;line-height:1.5;">{desc}</div>' if desc else ''}
            </div>''')
        C.append('</div>')

    C.append('</div>')  # 右栏
    C.append('</div>')  # 两栏主体

    # 底部
    C.append(f'''<div style="display:flex;justify-content:space-between;align-items:center;padding-top:20px;">
      <div style="font-size:12.5px;color:#5B7194;">{note}</div>
      <div style="font-size:12.5px;color:#5B7194;letter-spacing:1px;">591IQ · DAILY MONITOR</div>
    </div>''')

    C.append('</div></div>')
    return "".join(C)


def render(spec_path, out_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    html = build_html(spec)
    tmp_html = os.path.abspath(os.path.join(os.path.dirname(out_path) or ".",
                                            "_tmp_info.html"))
    with open(tmp_html, "w", encoding="utf-8") as f:
        f.write(html)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/local/bin/chromium",
                                    args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1500, "height": 1000},
                                device_scale_factor=2)
        page.goto("file://" + tmp_html)
        page.wait_for_timeout(300)
        page.screenshot(path=out_path, full_page=True)
        browser.close()
    os.remove(tmp_html)
    print("已生成:", out_path)


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "--spec" or sys.argv[3] != "-o":
        print(__doc__)
        sys.exit(1)
    render(sys.argv[2], sys.argv[4])
