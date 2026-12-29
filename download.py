import os
import sys
import argparse
import json
import subprocess
import static_ffmpeg
from mutagen.mp3 import MP3

# ── resolve ffmpeg from static-ffmpeg ─────────────────────────────────────────
static_ffmpeg.add_paths()          # adds bundled ffmpeg/ffprobe to PATH
import shutil
FFMPEG = shutil.which("ffmpeg")
if not FFMPEG:
    print("ERROR: ffmpeg not found even after static_ffmpeg.add_paths()", file=sys.stderr)
    sys.exit(1)
print(f"[OK] ffmpeg: {FFMPEG}")

# ── settings ──────────────────────────────────────────────────────────────────
CHANNEL_URL  = "https://www.youtube.com/watch?v=-L5eLyV7mz4&list=PLWyeyfazq0lXsxIbyhX4ywHoYg8t_vtkR"
ARTIST       = "Mr Eazi"
OUTPUT_DIR   = os.path.join(os.path.dirname(__file__), "output")
KEEP_VIDEO   = False                # also save each video as an MP4
VIDEO_QUALITY = "Highest"           # Highest, Medium (up to 720p) or Lowest
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── helpers (shared with the GUI in app.py) ──────────────────────────────────
from app import (
    JS_RUNTIMES,
    VIDEO_FORMATS,
    _SMART_QUOTES_RE,
    _extract_title as extract_title,
    _random_pause  as random_pause,
    _safe_filename as safe_filename,
    _tag_mp3       as tag_mp3,
)

# ── command line (overrides the settings above) ──────────────────────────────
# python download.py [url] [--keep-video] [--quality highest|medium|lowest]
# A URL overrides CHANNEL_URL; files are then named after the full video title.
parser = argparse.ArgumentParser(description="Download YouTube videos or playlists as tagged MP3s.")
parser.add_argument("url", nargs="?",
                    help="video or playlist URL (default: CHANNEL_URL in this file)")
parser.add_argument("--keep-video", action="store_true", default=KEEP_VIDEO,
                    help="also save each video as an MP4 next to its MP3")
parser.add_argument("--quality", choices=[q.lower() for q in VIDEO_FORMATS],
                    default=VIDEO_QUALITY.lower(),
                    help="video quality for --keep-video (default: %(default)s); "
                         "medium is the best at or below 720p")
args = parser.parse_args()

URL_ARG       = args.url
SOURCE_URL    = URL_ARG or CHANNEL_URL
KEEP_VIDEO    = args.keep_video
VIDEO_QUALITY = args.quality.capitalize()


# ── Step 1: collect all video entries from the channel page ───────────────────
print(f"\n[->] Fetching video list from {SOURCE_URL} ...")

import yt_dlp

ydl_flat_opts = {
    "quiet":           True,
    "extract_flat":    "in_playlist",
    "playlist_items":  "1-50",          # grab up to 50; channel only has 11
    "skip_download":   True,
    "js_runtimes":     JS_RUNTIMES,     # Deno or Node, for YouTube's JS challenge
}
if URL_ARG:
    del ydl_flat_opts["playlist_items"]  # a URL passed in gets the whole playlist

with yt_dlp.YoutubeDL(ydl_flat_opts) as ydl:
    info = ydl.extract_info(SOURCE_URL, download=False)

entries = info.get("entries") or [info]  # a single video has no entries
print(f"[OK] Found {len(entries)} video(s)\n")

# ── Step 2: download + convert each video ────────────────────────────────────
used_stems = set()
downloaded = False   # random pause before every download but the first (see app.PAUSE_MIN)
for idx, entry in enumerate(entries, 1):
    video_url   = entry.get("url") or f"https://www.youtube.com/watch?v={entry['id']}"
    yt_title    = entry.get("title", f"track_{idx}")
    if URL_ARG:
        song_title = yt_title.strip()
        file_stem  = safe_filename(song_title)
        artist     = entry.get("channel") or entry.get("uploader") or ""
    else:
        artist      = ARTIST
        song_title  = extract_title(yt_title)
        file_stem   = safe_filename(f"{ARTIST} - {song_title}")
        # An earlier track in this list already got that name: use the full title
        if file_stem in used_stems:
            song_title = _SMART_QUOTES_RE.sub('', yt_title).strip()
            file_stem  = safe_filename(f"{ARTIST} - {song_title}")
        used_stems.add(file_stem)
        # Clashes are checked without the number; the file name includes it
        file_stem   = safe_filename(f"{ARTIST} - {idx:02d} - {song_title}")
    out_path    = os.path.join(OUTPUT_DIR, f"{file_stem}.mp3")

    print(f"[{idx:02d}/{len(entries):02d}] {yt_title}")
    print(f"         title  -> {song_title}")
    print(f"         file   -> {file_stem}.mp3")

    video_path  = os.path.join(OUTPUT_DIR, f"{file_stem}.mp4")
    need_mp3    = not os.path.exists(out_path)
    need_video  = KEEP_VIDEO and not os.path.exists(video_path)
    if not need_mp3 and not need_video:
        print("         [SKIP] already exists\n")
        continue

    if need_mp3:
        # yt-dlp options: best audio -> ffmpeg -> mp3 @ 320 kbps
        ydl_dl_opts = {
            "format":           "bestaudio/best",
            "ffmpeg_location":  os.path.dirname(FFMPEG),
            "outtmpl":          os.path.join(OUTPUT_DIR, f"{file_stem}.%(ext)s"),
            "postprocessors": [
                {
                    "key":            "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "320",   # fixed 320 kbps CBR via --audio-quality
                }
            ],
            # Force constant bit-rate (CBR) -- yt-dlp passes -b:a when quality is numeric
            "postprocessor_args": {
                "ffmpeg": ["-b:a", "320k"]       # explicitly enforce CBR 320
            },
            "quiet":   False,
            "verbose": False,
            "noplaylist": True,
            "js_runtimes": JS_RUNTIMES,
        }

        if downloaded:
            random_pause(print)
        downloaded = True
        try:
            with yt_dlp.YoutubeDL(ydl_dl_opts) as ydl:
                ydl.download([video_url])
        except Exception as exc:
            print(f"    [FAIL] Download failed: {exc}\n")
            continue

        # tag the resulting mp3
        if os.path.exists(out_path):
            tag_mp3(out_path, song_title, artist, idx)
            print(f"    [TAGGED] {os.path.basename(out_path)}")
        else:
            print(f"    [WARN] expected output not found: {out_path}")

    # A separate download, so the MP3 above always comes from the best audio
    # stream whatever video quality was chosen (formats: see app.VIDEO_FORMATS)
    if need_video:
        print(f"    [->] Video, {VIDEO_QUALITY.lower()} quality ...")
        ydl_video_opts = {
            "format":              VIDEO_FORMATS[VIDEO_QUALITY],
            "ffmpeg_location":     os.path.dirname(FFMPEG),
            "outtmpl":             os.path.join(OUTPUT_DIR, f"{file_stem}.%(ext)s"),
            "merge_output_format": "mp4",
            # A single-file fallback may not be MP4; repackage it (no re-encode)
            "postprocessors":      [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
            "quiet":   False,
            "verbose": False,
            "noplaylist": True,
            "js_runtimes": JS_RUNTIMES,
        }

        if downloaded:
            random_pause(print)
        downloaded = True
        try:
            with yt_dlp.YoutubeDL(ydl_video_opts) as ydl:
                vinfo = ydl.extract_info(video_url)
        except Exception as exc:
            print(f"    [FAIL] Video download failed: {exc}\n")
            continue

        if os.path.exists(video_path):
            vcodec = (vinfo.get("vcodec") or "?").split(".")[0]
            print(f"    [VIDEO] {os.path.basename(video_path)} ({vinfo.get('height') or '?'}p {vcodec})")
        else:
            print(f"    [WARN] expected output not found: {video_path}")

    print()

print("[DONE] All done!  Files are in:", OUTPUT_DIR)
