"""
download_video.py  --  Download the highest resolution video from a YouTube URL.

Usage:
    python download_video.py <youtube_url> [output_dir]

    output_dir defaults to ./video_output
"""

import os
import sys
import static_ffmpeg
import shutil
import yt_dlp

# ── resolve ffmpeg ─────────────────────────────────────────────────────────────
static_ffmpeg.add_paths()
FFMPEG = shutil.which("ffmpeg")
if not FFMPEG:
    print("ERROR: ffmpeg not found even after static_ffmpeg.add_paths()", file=sys.stderr)
    sys.exit(1)
print(f"[OK] ffmpeg: {FFMPEG}")

# ── args ───────────────────────────────────────────────────────────────────────
if len(sys.argv) < 2:
    print(__doc__)
    sys.exit(1)

VIDEO_URL  = sys.argv[1]
OUTPUT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "video_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

print(f"[->] URL        : {VIDEO_URL}")
print(f"[->] Output dir : {OUTPUT_DIR}\n")

# ── yt-dlp options ─────────────────────────────────────────────────────────────
# Format selection (in priority order):
#   1. Best H.264 (avc) MP4 video  +  best M4A audio  -> stream-copy both into MP4, zero re-encoding
#   2. Best MP4 video              +  best M4A audio  -> stream-copy into MP4
#   3. Any bestvideo               +  bestaudio       -> ffmpeg re-encodes audio to AAC, copies video
#   4. Single best combined format as final fallback
ydl_opts = {
    "format":              "bestvideo[vcodec^=avc][ext=mp4]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",
    "ffmpeg_location":     os.path.dirname(FFMPEG),
    "merge_output_format": "mp4",
    "outtmpl":             os.path.join(OUTPUT_DIR, "%(title)s.%(ext)s"),
    "noplaylist":          True,
    "js_runtimes":         {"deno": {}, "node": {}},   # for YouTube's JS challenge
    "quiet":               False,
    "verbose":             False,
    # Write a .info.json alongside the video so metadata is always available
    "writeinfojson":       True,
    "postprocessor_args": {
        # Copy video stream as-is; encode audio to AAC if it isn't already M4A-compatible
        "ffmpeg": ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    },
}

# ── download ───────────────────────────────────────────────────────────────────
try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(VIDEO_URL, download=True)
        final_title = info.get("title", "unknown")
        print(f"\n[DONE] Downloaded: {final_title}")
        print(f"[DONE] Saved to  : {OUTPUT_DIR}")
except yt_dlp.utils.DownloadError as exc:
    print(f"\n[FAIL] {exc}", file=sys.stderr)
    sys.exit(1)
