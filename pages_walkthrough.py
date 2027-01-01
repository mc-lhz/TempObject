#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多页面本地走查：登录后台后用 hash 直达各二级路由，逐页截图。
截图输出到 /workspace/dxznjy-mock/pages/<页面名>.png
"""
import re
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
INJECT = HERE / "__dev-auth.js"
OUT = HERE / "pages"
OUT.mkdir(exist_ok=True)

# 页面名 -> 路由 hash
TARGETS = [
    ("我的桌面", "/dashboard/dashboard"),
    ("学员列表", "/student/studentList"),
    ("经销商列表", "/areas/areasDealerLists"),
    ("合同管理", "/contractManagement"),
    ("渠道管理", "/channel/index"),
    ("历史版本", "/historyVersion/divisionList"),
]

script = INJECT.read_text(encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    ctx = browser.new_context(viewport={"width": 1600, "height": 950}, ignore_https_errors=True)
    tok = re.search(r'var FAKE_TOKEN = "([^"]+)"', script).group(1)
    ctx.add_cookies([
        {"name": "Admin-Token", "value": tok, "domain": ".dxznjy.com", "path": "/", "secure": True, "same_site": "Lax"},
        {"name": "zx-Token", "value": tok, "domain": ".dxznjy.com", "path": "/", "secure": True, "same_site": "Lax"},
    ])
    ctx.add_init_script(script=script)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:120]))

    print("[walk] 打开站点…")
    page.goto("https://manage.dxznjy.com/", wait_until="domcontentloaded", timeout=60000)
    time.sleep(16)  # 等守卫走通 + dashboard 渲染

    for name, route in TARGETS:
        errs.clear()
        page.evaluate("h=>{location.hash=h}", "#" + route)
        time.sleep(8)  # 等页面数据 mock 返回 + 渲染
        shot = OUT / f"{name}.png"
        page.screenshot(path=str(shot), full_page=True)
        tag = "（无报错）" if not errs else f"（报错 x{len(errs)}: {errs[0]}）"
        print(f"[walk] {name} -> {shot.name}  hash={page.url.split('#')[-1]}  {tag}")

    browser.close()
print("[walk] 完成")
