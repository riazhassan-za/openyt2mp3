"""
fetch_deno.py  --  Download the pinned Deno release into vendor/deno for the build.

yt-dlp runs YouTube's JavaScript challenge in Deno. Bundling it in the
executable means users do not have to install a JavaScript runtime.

Both files are checked against SHA-256 hashes pinned below, so a changed or
tampered download fails the build instead of being shipped. To upgrade, change
the version and both hashes together (the zip's hash is published next to it
on the release page as deno-x86_64-pc-windows-msvc.zip.sha256sum).
"""

import hashlib
import os
import sys
import urllib.request
import zipfile

DENO_VERSION = "2.9.10"
ZIP_URL      = f"https://github.com/denoland/deno/releases/download/v{DENO_VERSION}/deno-x86_64-pc-windows-msvc.zip"
ZIP_SHA256   = "a450f28de01bcad49005eb4a1963883e871c19a0a1f642292882e5d079f3482d"
LICENSE_URL  = f"https://raw.githubusercontent.com/denoland/deno/v{DENO_VERSION}/LICENSE.md"
LICENSE_SHA256 = "f62497fffecc0852960c8d3e6934b9db86d16396e9b604072e923892cae3a588"

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "deno")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, path, expected):
    """Download url to path unless a file with the expected hash is already there."""
    if os.path.exists(path) and sha256(path) == expected:
        print(f"[OK] {os.path.basename(path)} already downloaded")
        return
    print(f"[->] Downloading {url}")
    urllib.request.urlretrieve(url, path)
    actual = sha256(path)
    if actual != expected:
        os.remove(path)
        sys.exit(f"ERROR: SHA-256 mismatch for {url}\n  expected {expected}\n  got      {actual}")
    print(f"[OK] {os.path.basename(path)} verified")


os.makedirs(OUT_DIR, exist_ok=True)
zip_path = os.path.join(OUT_DIR, "deno.zip")
fetch(ZIP_URL, zip_path, ZIP_SHA256)
fetch(LICENSE_URL, os.path.join(OUT_DIR, "LICENSE.md"), LICENSE_SHA256)

with zipfile.ZipFile(zip_path) as z:
    z.extract("deno.exe", OUT_DIR)
print(f"[OK] Deno {DENO_VERSION} ready in {OUT_DIR}")
