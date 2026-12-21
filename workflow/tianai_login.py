"""天爱(tianai)滑块验证码端侧求解 + 门户登录 → ssoToken

关键点（2026-12-22 实测 20/20）：
1. 定位用「轮廓梯度 + 内部色度」双线索融合：缺口是一块描了边、被压灰的拼图剪影，
   其轮廓梯度均值是全图最高处、内部 RGB 色度（max-min）最低处，两者 z-score 相加取峰。
2. 校验接口 /captcha/captcha!check.action 用「百分比」判定成功：
       movePercent = moveX / bgImageWidth  ≈  缺口位移 / 600，容差 0.02。
   所以 bgImageWidth 必须与 moveX 的单位一致（都传缩放后 318，或都传原始 600），
   否则即使定位精确也恒 4001 基础校验失败。
"""
import base64
import hashlib
import io
import json
import math
import os
import random
import statistics as st
import subprocess
import sys
import time

from PIL import Image

BASE = "https://xmyz.xmedu.cn"
HERE = os.path.dirname(os.path.abspath(__file__))
CJ = os.path.join(HERE, ".tianai_login_cookie.txt")
CONFIG = os.path.join(HERE, "config.json")


def curl(url, method="GET", data=None, ctype=None, follow=True, timeout=25):
    cmd = ["curl", "-s", "--max-time", str(timeout), "-c", CJ, "-b", CJ, "-X", method,
           "-H", "X-Requested-With: XMLHttpRequest",
           "-H", "Referer: " + BASE + "/manager.html",
           "-H", "Origin: " + BASE,
           "-H", "User-Agent: Mozilla/5.0"]
    cmd += ["-L"] if follow else ["-i"]
    if ctype:
        cmd += ["-H", "Content-Type: " + ctype]
    if data is not None:
        cmd += ["--data-raw", data]
    cmd.append(url)
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout + 15, errors="replace").stdout


def locate(bg_img, tp_img):
    """返回 (shift, grad_score, chroma_score)：shift 为模板左上角在 600 宽背景上的 x。"""
    W, H = bg_img.size
    px = bg_img.load()
    lum = [[0.299 * px[x, y][0] + 0.587 * px[x, y][1] + 0.114 * px[x, y][2]
            for x in range(W)] for y in range(H)]
    grad = [[0.0] * W for _ in range(H)]
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            grad[y][x] = math.hypot(lum[y][x + 1] - lum[y][x - 1],
                                    lum[y + 1][x] - lum[y - 1][x])
    chroma = [[max(px[x, y]) - min(px[x, y]) for x in range(W)] for y in range(H)]

    alpha = tp_img.split()[3]
    ap = alpha.load()
    x0, y0, x1, y1 = alpha.getbbox()
    mask = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if ap[x, y] > 128]
    mset = set(mask)
    bnd = [(x, y) for (x, y) in mask
           if any((x + dx, y + dy) not in mset for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    nm, nb = len(mask), len(bnd)

    rows = []
    for s in range(0, W - tp_img.size[0] + 1):
        gs = sum(grad[y][s + x] for x, y in bnd) / nb
        cs = sum(chroma[y][s + x] for x, y in mask) / nm
        rows.append((s, gs, cs))
    gvals = [r[1] for r in rows]
    cvals = [r[2] for r in rows]
    gm, gsd = st.mean(gvals), st.pstdev(gvals) or 1
    cm, csd = st.mean(cvals), st.pstdev(cvals) or 1
    best = max(rows, key=lambda t: (t[1] - gm) / gsd - (t[2] - cm) / csd)
    return best[0], best[1], best[2]


def make_track(move_x, start_page=(420, 470)):
    now = int(time.time() * 1000)
    random.seed(now)
    total = random.randint(800, 1200)
    track = [{"x": 0, "y": 0, "type": "down", "t": 0}]
    tcur = 0
    n = 25
    for i in range(1, n):
        p = i / n
        e = 3 * p * p - 2 * p ** 3
        tcur += max(8, int(total / n) + random.randint(-10, 10))
        track.append({"x": max(0, min(move_x, round(move_x * e) + random.randint(-1, 1))),
                      "y": random.randint(-1, 1), "type": "move", "t": tcur})
    tcur += random.randint(80, 200)
    track.append({"x": move_x, "y": 0, "type": "up", "t": tcur})
    return track, now, tcur


def solve(max_rounds=3):
    """打开 manager.html 建会话并求解，成功返回 captchaToken。"""
    curl(BASE + "/manager.html")
    for _ in range(max_rounds):
        d = json.loads(curl(BASE + "/captcha/captcha!gen.action", "POST", "{}",
                            "application/json;charset=UTF-8"))["data"]
        bg = Image.open(io.BytesIO(base64.b64decode(d["backgroundImage"].split(",")[1]))).convert("RGB")
        tp = Image.open(io.BytesIO(base64.b64decode(d["templateImage"].split(",")[1]))).convert("RGBA")
        shift, _, _ = locate(bg, tp)
        # 关键：bgImageWidth 与 moveX 用同一坐标系（这里是 600 原始像素）
        move_x = max(0, min(600, shift))
        track, now, end_t = make_track(move_x)
        body = {"id": d["id"], "data": {
            "bgImageWidth": 600, "bgImageHeight": 360,
            "templateImageWidth": 110, "templateImageHeight": 360,
            "startTime": now - 120, "stopTime": now + end_t + 300,
            "trackList": track, "moveX": move_x, "moveY": 0, "end": 242,
            "clickCount": 1, "movePercent": 100, "currentCaptchaId": d["id"],
            "startX": 0, "startY": 0}}
        jj = json.loads(curl(BASE + "/captcha/captcha!check.action", "POST",
                             json.dumps(body), "application/json;charset=UTF-8"))
        if jj.get("success") and jj.get("code") == 200:
            tok = jj.get("data")
            return tok.get("token") if isinstance(tok, dict) else tok
        print("check 失败: code=%s msg=%s shift=%s" % (jj.get("code"), jj.get("msg"), shift))
    return None


def login_student(uid, password):
    """验证码求解 → j_spring_security_check → 返回 (成功?, 正文)。"""
    token = solve()
    if not token:
        return False, ""
    ph = hashlib.sha1(password.encode()).hexdigest()
    raw = curl(BASE + "/j_spring_security_check", "POST",
               "j_username=%s&j_password=%s&captchaToken=%s&remember-me=on&lang=" % (uid, ph, token),
               "application/x-www-form-urlencoded", follow=False)
    body = raw.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in raw else raw
    flat = body.replace(" ", "")
    return ('"success":true' in flat and '"loggedIn":true' in flat), body


def to_sso_token():
    """用已登录的门户会话换 591iq ssoToken（必须带 Referer，否则 302→404）。"""
    cmd = ["curl", "-s", "-L", "-o", "/dev/null", "-w", "%{url_effective}", "--max-time", "40",
           "-c", CJ, "-b", CJ, "-H", "Referer: " + BASE + "/manager.html",
           BASE + "/account/open-api/iqboard!login.action?terminal=computer&service=CQES"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    i = out.find("token=")
    if i < 0:
        return None
    tok = out[i + len("token="):i + len("token=") + 32]
    return tok if len(tok) == 32 and all(c in "0123456789abcdef" for c in tok) else None


if __name__ == "__main__":
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    t0 = time.time()
    ok, body = login_student(cfg["student_id"], cfg["password"])
    print("门户登录:", "OK" if ok else "FAIL", "%.2fs" % (time.time() - t0))
    if ok:
        tok = to_sso_token()
        print("ssoToken:", (tok[:6] + "…" + tok[-4:]) if tok else None)
        if tok:
            open(os.path.join(HERE, ".tianai_last_token.txt"), "w").write(tok)
    sys.exit(0 if ok else 1)