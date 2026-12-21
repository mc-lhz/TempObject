#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML → PNG 通用渲染器（chromium 截图，1500 宽，高度自适应）。

用法:
  python3 html_to_png.py <input.html> -o <out.png> [--width 1500] [--scale 2]

每日自动化：AI 通读 diff 后自由编写定制 HTML（布局/配色/图表完全自由），
再调用本脚本渲染为 PNG 配图。
"""
import argparse
import os
import sys


def render(html_path, out_path, width=1500, scale=2):
    html_path = os.path.abspath(html_path)
    if not os.path.exists(html_path):
        print("HTML 不存在:", html_path)
        return 1
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/local/bin/chromium",
                                    args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": width, "height": 900},
                                device_scale_factor=scale)
        page.goto("file://" + html_path)
        page.wait_for_timeout(350)
        page.screenshot(path=out_path, full_page=True)
        browser.close()
    print("已渲染:", out_path)
    return 0


def main():
    ap = argparse.ArgumentParser(description="HTML → PNG")
    ap.add_argument("html")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--width", type=int, default=1500)
    ap.add_argument("--scale", type=int, default=2)
    a = ap.parse_args()
    sys.exit(render(a.html, a.out, a.width, a.scale))


if __name__ == "__main__":
    main()
