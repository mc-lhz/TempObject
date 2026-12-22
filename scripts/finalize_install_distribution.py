#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate MD5 descriptors and optionally extract missing components."""
import argparse
import hashlib
import os
import zipfile


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_descriptor(path):
    out = path + ".xml"
    if os.path.exists(out):
        return
    with open(out, "w", encoding="utf-8") as f:
        f.write("<MSAC>\n\t<Md5>%s</Md5>\n</MSAC>\n" % md5_file(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--extract", action="append", default=[], help="relative path to extract from update.zip")
    args = ap.parse_args()

    update_dir = os.path.join(args.root, "update")
    zip_path = os.path.join(args.root, "update.zip")
    if os.path.isfile(zip_path) and args.extract:
        with zipfile.ZipFile(zip_path) as z:
            names = set(z.namelist())
            for rel in args.extract:
                dst = os.path.join(update_dir, rel)
                if os.path.exists(dst):
                    continue
                src = next((n for n in (f"bundle/{rel}", f"bundle/update/{rel}") if n in names), None)
                if not src:
                    continue
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(src) as inp, open(dst, "wb") as out:
                    shutil_copy(inp, out)

    for dp, dn, fns in os.walk(update_dir):
        for fn in fns:
            p = os.path.join(dp, fn)
            if not fn.lower().endswith(".xml"):
                write_descriptor(p)
    for p in (zip_path, os.path.join(args.root, "agent-setup.exe"), os.path.join(args.root, "deployer.zip")):
        if os.path.isfile(p):
            write_descriptor(p)
    print("DONE")


def shutil_copy(inp, out):
    while True:
        b = inp.read(1024 * 1024)
        if not b:
            break
        out.write(b)


if __name__ == "__main__":
    main()
