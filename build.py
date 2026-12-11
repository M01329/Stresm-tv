#!/usr/bin/env python3
"""Builds a ready-to-package folder for every TV platform from the shared www/ app.
   python3 build.py   ->  dist/samsung-tizen, dist/lg-webos, dist/web
                          and copies www/ into the Android TV project."""
import shutil, os
root = os.path.dirname(os.path.abspath(__file__))
www, dist = os.path.join(root, "www"), os.path.join(root, "dist")
shutil.rmtree(dist, ignore_errors=True)

def make(name, extra_dir):
    out = os.path.join(dist, name)
    shutil.copytree(www, out)
    if extra_dir:
        for f in os.listdir(extra_dir):
            shutil.copy(os.path.join(extra_dir, f), out)
    print("built", out)

make("samsung-tizen", os.path.join(root, "platforms", "tizen"))
make("lg-webos", os.path.join(root, "platforms", "webos"))
make("web", None)
assets = os.path.join(root, "platforms", "android-tv", "app", "src", "main", "assets", "www")
shutil.rmtree(assets, ignore_errors=True)
shutil.copytree(www, assets)
print("copied app into", assets)
