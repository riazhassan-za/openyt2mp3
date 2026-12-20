# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("customtkinter")

# static_ffmpeg resolves binaries relative to its own __file__, which in the
# frozen bundle is sys._MEIPASS/static_ffmpeg/run.py.  get_platform_dir()
# therefore returns sys._MEIPASS/static_ffmpeg/bin/win32 — mirror that layout.
# Include installed.crumb so it treats the binaries as already-downloaded and
# skips the network fetch entirely.
static_ffmpeg_src = "venv/Lib/site-packages/static_ffmpeg"
binaries = [
    (f"{static_ffmpeg_src}/bin/win32/ffmpeg.exe",  "static_ffmpeg/bin/win32"),
    (f"{static_ffmpeg_src}/bin/win32/ffprobe.exe", "static_ffmpeg/bin/win32"),
]
datas += [
    (f"{static_ffmpeg_src}/bin/win32/installed.crumb", "static_ffmpeg/bin/win32"),
]

# Deno solves YouTube's JavaScript challenge; app.py points yt-dlp at
# sys._MEIPASS/deno/deno.exe. fetch_deno.py (run by build.bat) puts it in vendor.
binaries += [("vendor/deno/deno.exe", "deno")]
datas += [("vendor/deno/LICENSE.md", "deno")]

# The window loads the icon at run time; the exe's own icon is below.
datas += [("app.ico", ".")]

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=["yt_dlp", "mutagen", "static_ffmpeg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OpenYT2MP3",
    debug=False,
    strip=False,
    upx=False,           # UPX can trigger AV false-positives on Windows
    console=False,       # no terminal window — GUI only
    icon="app.ico",      # drawn by tools/make-icon.ps1
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="OpenYT2MP3",
)
