"""发布 2026-12-21 周更记录：给 uploadImage 加长超时与重试后再走 PublishActivity。"""
import json
import os
import sys
import time
import uuid
import urllib.request

SK = "/home/user/.doubao/agent_mode/workspace/.user_skills/591iqautomatic"
sys.path.insert(0, os.path.join(SK, "tools", "RecordCenter"))
sys.path.insert(1, os.path.join(SK, "tools"))

import RecordWrite as RW  # noqa: E402
from Access.HttpTransport import BASE, IQError, unwrapEnvelope  # noqa: E402


def uploadImage_retry(self, pathOrBytes, filename="image.jpg",
                      mime="image/jpeg", objType="25"):
    raw = pathOrBytes if isinstance(pathOrBytes, bytes) else open(pathOrBytes, "rb").read()
    last = None
    for attempt in range(1, 6):
        boundary = "----iq" + uuid.uuid4().hex

        def part(name, value, fn=None, ct=None):
            s = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
            if fn:
                s += f'; filename="{fn}"'
            s += "\r\n" + (f"Content-Type: {ct}\r\n\r\n" if fn else "\r\n\r\n")
            if not isinstance(value, bytes):
                value = str(value).encode("utf-8")
            return s.encode() + value + b"\r\n"

        body = (part("file", raw, fn=filename, ct=mime)
                + part("objType", objType) + part("id", "WU_FILE_1")
                + part("type", mime) + f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(BASE + "/announcement/upload", data=body,
                                     method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("AccessToken", self.ssoToken)
        req.add_header("clientos", "pc")
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                out = json.loads(r.read().decode("utf-8"))
            out = unwrapEnvelope(out, "/announcement/upload")
            if not isinstance(out, dict) or not out.get("imageUrl"):
                raise IQError(f"upload -> {out}")
            print(f"[upload] {filename} {len(raw)/1024:.0f}KB ok in {time.time()-t0:.1f}s "
                  f"(try {attempt})", flush=True)
            return out["imageUrl"]
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"[upload] {filename} {len(raw)/1024:.0f}KB 第{attempt}次失败 "
                  f"{time.time()-t0:.1f}s: {type(e).__name__}", flush=True)
            time.sleep(5 * attempt)
    raise last


RW.WriteMixin.uploadImage = uploadImage_retry

import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location(
    "PublishActivity", os.path.join(SK, "tools", "RecordCenter", "PublishActivity.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

D = "/home/user/Doubao/chats/38445446903551234/591iq_daily_monitor"
TOKEN = sys.argv[1]
imgs = [f"{D}/change_20261221_{i}.png" for i in range(1, 6)] + \
       [f"{D}/chart_overview_20261221.png", f"{D}/chart_repo_20261221.png"]
argv = ["PublishActivity", "--title", "GitHub/Gitee 仓库更新总结（2026-12-21）",
        "--content-file", f"{D}/record_body.txt", "--token", TOKEN, "--yes"]
for p in imgs:
    argv += ["--image", p]
sys.argv = argv
sys.exit(mod.main())
