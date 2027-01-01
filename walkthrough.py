#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
鼎校管理后台本地走查：用 Playwright 打开 manage.dxznjy.com，
在页面脚本执行前注入 __dev-auth.js（等价于服务器注入），等待渲染后截图。

用法：
    python3 walkthrough.py [截图路径] [等待秒数]
默认截图到 /workspace/dxznjy-mock/walkthrough.png
"""
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
INJECT = HERE / "__dev-auth.js"
SHOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "walkthrough.png"
WAIT = int(sys.argv[2]) if len(sys.argv) > 2 else 18
URL = "https://manage.dxznjy.com/"

script = INJECT.read_text(encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    ctx = browser.new_context(viewport={"width": 1600, "height": 950}, ignore_https_errors=True)
    # cookie 必须由浏览器上下文注入：init script 阶段 document.cookie 在 https 下写入受限
    ctx.add_cookies([
        {"name": "Admin-Token", "value": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMDAwMDAiLCJ1c2VySWQiOjEwMDAwMCwidXNlcm5hbWUiOiJkZXZhZG1pbiIsInJvbGVUYWciOiJhZG1pbiIsImlhdCI6MTc5NzM1MDc0NCwiZXhwIjoxOTAwMDAwMDAwfQ.eyJzaWciOiJkZXZsb2NhbCJ9x", "domain": ".dxznjy.com", "path": "/", "secure": True, "same_site": "Lax"},
        {"name": "zx-Token", "value": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMDAwMDAiLCJ1c2VySWQiOjEwMDAwMCwidXNlcm5hbWUiOiJkZXZhZG1pbiIsInJvbGVUYWciOiJhZG1pbiIsImlhdCI6MTc5NzM1MDc0NCwiZXhwIjoxOTAwMDAwMDAwfQ.eyJzaWciOiJkZXZsb2NhbCJ9x", "domain": ".dxznjy.com", "path": "/", "secure": True, "same_site": "Lax"},
    ])
    # 在任何页面脚本（含 app.js）之前注入 mock 层（localStorage + XHR/fetch 拦截）
    ctx.add_init_script(script=script)
    page = ctx.new_page()

    errors = []
    page.on("pageerror", lambda e: errors.append("PAGEERROR: " + str(e)))
    console = []
    page.on("console", lambda m: console.append(m.type + ": " + m.text))

    print("[walkthrough] 打开", URL)
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    print("[walkthrough] 等待渲染 %ds ..." % WAIT)
    time.sleep(WAIT)

    try:
        url = page.url
        title = page.title()
    except Exception as e:
        url, title = "?", "?error:" + str(e)

    print("[walkthrough] 当前 URL:", url)
    print("[walkthrough] 标题:", title)
    print("[walkthrough] devAuth 状态:", page.evaluate("() => window.__dxDevAuth && window.__dxDevAuth.status()"))

    SHOT.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOT), full_page=True)
    print("[walkthrough] 截图已保存:", SHOT)

    # 输出关键日志（便于排查）
    print("\n----- console (dev-auth / 关键) -----")
    for line in console:
        if any(k in line for k in ["dev-auth", "error", "Error", " menus", "accessedRouters", "登录流程"]):
            print(line[:300])
    print("\n----- page errors -----")
    for e in errors[:20]:
        print(e[:300])

    browser.close()
