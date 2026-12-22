#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sanitized install distribution server.

Serves an install page and files from a local download root. No credentials,
request bodies, or real target addresses are logged or embedded.
"""
import argparse
import base64
import hashlib
import os
from flask import Flask, Response, request, send_file

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_ROOT = os.environ.get("ASM_DOWNLOAD_ROOT", os.path.join(BASE_DIR, "downloads"))
UPDATE_DIR = os.path.join(DOWNLOAD_ROOT, "update")


def _safe_path(rel):
    root = os.path.realpath(DOWNLOAD_ROOT)
    target = os.path.realpath(os.path.join(root, rel.replace("/", os.sep)))
    try:
        if os.path.commonpath([root, target]) != root:
            return None
    except ValueError:
        return None
    return target


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _send(path):
    r = send_file(path, as_attachment=False)
    r.headers["Content-MD5"] = base64.b64encode(bytes.fromhex(_md5(path))).decode()
    r.headers["Content-Length"] = str(os.path.getsize(path))
    return r


@app.get("/install")
def install_page():
    html = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>Client Install</title><style>body{font-family:Segoe UI,Arial;margin:40px;background:#f5f7fa}
main{max-width:760px;margin:auto;background:white;padding:32px;border-radius:12px;box-shadow:0 4px 18px #0002}
a{display:inline-block;margin:8px 12px 8px 0;padding:10px 16px;background:#1769aa;color:white;text-decoration:none;border-radius:6px}
code{background:#eef1f5;padding:2px 6px;border-radius:4px}</style></head><body><main>
<h1>客户端安装分发</h1><p>本页面仅用于隔离实验环境。</p>
<h3>官方部署器</h3><p><a href="/download/deployer.zip">deployer.zip</a><a href="/download/agent-setup.exe">agent-setup.exe</a></p>
<h3>完整安装包</h3><p><a href="/download/full-installer.exe">full-installer.exe</a><a href="/download/update.zip">update.zip</a></p>
<h3>使用步骤</h3><ol><li>解压 deployer.zip。</li><li>以管理员身份运行 agent-setup.exe。</li>
<li>安装器从配置的控制器地址获取组件。</li><li>检查服务、代理进程与本地通信端口。</li></ol>
<p>下载根目录：<code>%s</code></p></main></body></html>""" % DOWNLOAD_ROOT
    return Response(html.encode("utf-8"), mimetype="text/html; charset=utf-8")


@app.get("/download/<path:rel>")
def download(rel):
    for candidate in (_safe_path(rel), _safe_path(os.path.join("update", rel))):
        if candidate and os.path.isfile(candidate):
            return _send(candidate)
    return Response("not found", status=404)


@app.get("/__check")
def check():
    return {"alive": 1, "download_root": DOWNLOAD_ROOT, "update_dir": UPDATE_DIR}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    os.makedirs(DOWNLOAD_ROOT, exist_ok=True)
    app.run(host=args.host, port=args.port, debug=False)
