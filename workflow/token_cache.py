#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ssoToken 缓存复用：发布前先试缓存 token，有效则跳过验证码环节。

用法:
  python3 token_cache.py get        # 读缓存并调 loginBySSOToken 验证；有效输出 token 退出 0，否则退出 1
  python3 token_cache.py set <token> # 写入缓存（chmod 600）

验证走 591iq API 网关：POST https://service.591iq.cn/account/loginBySSOToken
body=request={"data":{"ssoToken":"<token>"}}（form 编码），code==0 视为有效。
"""
import json
import os
import sys
import time
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "token_cache.json")
GATEWAY = "https://service.591iq.cn/account/loginBySSOToken"
UA = {"User-Agent": "591iq-token-cache/1.0", "Content-Type": "application/x-www-form-urlencoded"}


def verify(token):
    body = urllib.parse.urlencode({"request": json.dumps(
        {"data": {"ssoToken": token}}, ensure_ascii=False)}).encode("utf-8")
    req = urllib.request.Request(GATEWAY, data=body, headers=UA, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    return data.get("code") == 0


def main():
    if len(sys.argv) < 2:
        print("用法: token_cache.py get | set <ssoToken>")
        return 1
    if sys.argv[1] == "set":
        if len(sys.argv) < 3:
            print("缺少 token")
            return 1
        token = sys.argv[2].strip()
        if not re_fullhex(token):
            print("token 格式异常")
            return 1
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump({"token": token, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S")}, f)
        os.chmod(CACHE, 0o600)
        print("ssoToken 已缓存")
        return 0
    if sys.argv[1] == "get":
        if not os.path.exists(CACHE):
            print("无缓存 token")
            return 1
        try:
            token = json.load(open(CACHE, encoding="utf-8")).get("token", "")
        except Exception:
            print("缓存读取失败")
            return 1
        if not token:
            print("缓存为空")
            return 1
        try:
            ok = verify(token)
        except Exception as e:
            print("缓存验证失败（网络/网关错误）: %s" % str(e)[:80])
            return 1
        if ok:
            print(token)
            return 0
        print("缓存 token 已失效")
        return 1
    print("用法: token_cache.py get | set <ssoToken>")
    return 1


def re_fullhex(s):
    return len(s) == 32 and all(c in "0123456789abcdef" for c in s.lower())


if __name__ == "__main__":
    sys.exit(main())
