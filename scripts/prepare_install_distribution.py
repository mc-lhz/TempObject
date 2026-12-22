#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepare a sanitized install distribution directory from split archives."""
import argparse
import os
import shutil
import subprocess
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--volumes", required=True, help="directory containing update.7z.001 and bundle.zip.001")
    ap.add_argument("--output", required=True, help="destination directory")
    ap.add_argument("--7zr", dest="seven_zip", required=True, help="path to 7zr.exe")
    ap.add_argument("--deployer", help="optional deployer.zip")
    args = ap.parse_args()

    os.makedirs(args.output, exist_ok=True)
    update_vol = os.path.join(args.volumes, "update.7z.001")
    bundle_vol = os.path.join(args.volumes, "bundle.zip.001")
    if not os.path.isfile(update_vol) or not os.path.isfile(bundle_vol):
        raise SystemExit("missing split archive: update.7z.001 or bundle.zip.001")

    subprocess.run([args.seven_zip, "x", update_vol, "-o" + args.output, "-y"], check=True)

    extract_dir = os.path.join(args.output, "_bundle_extract")
    os.makedirs(extract_dir, exist_ok=True)
    subprocess.run([args.seven_zip, "x", bundle_vol, "-o" + extract_dir, "-y"], check=True)
    inner_zip = os.path.join(extract_dir, "bundle.zip")
    if not os.path.isfile(inner_zip):
        raise SystemExit("bundle.zip not found inside split archive")
    dst_zip = os.path.join(args.output, "update.zip")
    if os.path.exists(dst_zip):
        os.remove(dst_zip)
    shutil.move(inner_zip, dst_zip)

    if args.deployer:
        with zipfile.ZipFile(args.deployer) as z:
            z.extractall(args.output)

    with open(os.path.join(args.output, "README.txt"), "w", encoding="utf-8") as f:
        f.write("Install distribution\n")
        f.write("deployer.zip / agent-setup.exe / full-installer.exe / update.zip\n")
        f.write("Generated from split archives.\n")
    print("DONE", args.output)


if __name__ == "__main__":
    main()
