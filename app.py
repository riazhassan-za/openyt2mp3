import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import customtkinter as ctk
from tkinter import filedialog
import static_ffmpeg
import shutil
import yt_dlp
from mutagen.id3 import ID3, TIT2, TPE1, TPE2, TRCK, ID3NoHeaderError

static_ffmpeg.add_paths()
FFMPEG = shutil.which("ffmpeg")

# yt-dlp needs a JavaScript runtime to solve YouTube's challenge, or downloads
# fail with HTTP 403. The executable bundles Deno (see app.spec); run from
# source, an installed Deno or Node is used.
if getattr(sys, "frozen", False):
    JS_RUNTIMES = {"deno": {"path": os.path.join(sys._MEIPASS, "deno", "deno.exe")}, "node": {}}
else:
    JS_RUNTIMES = {"deno": {}, "node": {}}

HOMEPAGE = "https://github.com/riazhassan-za/openyt2mp3"

# Verified as a valid bech32 segwit v0 mainnet address before being shipped:
# a mistyped address would send donations nowhere recoverable.
DONATION_ADDRESS = "bc1q7qlhmvzuux2jpd85k8pwczhldtl4s4ptvh3crv"
DONATION_MESSAGE = (
    "Tired of being ripped off for basic software that should be free? "
    "Send donations to help fund ad-free/subs-free software for great justice.")

# Unicode escapes keep all Python syntax ASCII-safe.
# Matches: left/right double quotes, left/right single quotes, guillemets
_SMART_QUOTES_RE = re.compile(
    "[“”‘’«»]"
)

# When frozen by PyInstaller, __file__ is inside a temp extraction dir.
# Use the exe directory so output lands next to the executable.
if getattr(sys, "frozen", False):
    CURRENT_FOLDER = os.path.dirname(sys.executable)
else:
    CURRENT_FOLDER = os.path.dirname(os.path.abspath(__file__))

# Drawn by tools/make-icon.ps1; app.spec bundles it next to the program
ICON = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "app.ico")

# Fallbacks when a title has no " - ": first "double-quoted" text, then
# 'single-quoted' text, then [bracketed] text. Text in ( ) is left alone.
# Single quotes must not touch a letter on the outside, so apostrophes
# (Can't, Kiki's) are not treated as quotes.
_DOUBLE_QUOTED_RE = re.compile("\"([^\"]+)\"|“([^”]+)”")
_SINGLE_QUOTED_RE = re.compile(r"(?<!\w)'([^']+)'(?!\w)|(?<!\w)‘([^’]+)’(?!\w)")
_SQUARE_RE = re.compile(r"\[([^\[\]]+)\]")
# " - " or " – " (en dash) separates artist from track name
_DASH_RE = re.compile(" [-–] ")


def _extract_title(yt_title):
    parts = _DASH_RE.split(yt_title, 1)
    if len(parts) == 2:
        title = parts[1].strip()
    else:
        m = (_DOUBLE_QUOTED_RE.search(yt_title) or _SINGLE_QUOTED_RE.search(yt_title)
             or _SQUARE_RE.search(yt_title))
        title = next(g for g in m.groups() if g) if m else yt_title.strip()
    return _SMART_QUOTES_RE.sub("", title).strip()


# Separators that can sit between a name and a title: dashes, colons, bars,
# tildes, bullets, slashes and commas, alone or doubled ("//", "::")
_SEP = r"[-–—:|~•·/\\,]+"
# Words that credit a name: "ft. X", "feat. X", "by X", "with X", "x X", "& X"
_CREDIT = r"(?:feat\.?|ft\.?|featuring|with|by|vs\.?|x|&)"


def _strip_name(title, name):
    """Remove every occurrence of name from title, with the separators,
    square brackets or credit words around it. Text in ( ) is left exactly
    as it is. Returns title unchanged if the name is not there or nothing
    would be left."""
    # Any run of spaces between the name's words, matched case-insensitively,
    # optionally quoted, and never inside a longer word
    words = r"\s+".join(re.escape(w) for w in name.split())
    q = "[\"'“”‘’]?"
    n = r"(?<!\w)" + q + words + q + r"(?!\w)"
    # Set aside each ( ) group so nothing below can touch it
    groups = re.findall(r"\([^()]*\)", title)
    t = re.sub(r"\([^()]*\)", lambda m: "\0", title)
    for pattern in (
        r"^\s*" + n + r"\s*" + _SEP + r"\s*",                    # "Name - Title"
        r"\s*\[\s*(?:" + _CREDIT + r"\s+)?" + n + r"\s*\]",      # "[Name]", "[ft. Name]"
        r"\s*" + _SEP + r"\s*(?:" + _CREDIT + r"\s+)?" + n,      # "Title - Name", "Title | Name | x"
        r"\s+" + _CREDIT + r"\s+" + n,                           # "Title ft. Name"
        n,                                                       # anything left
    ):
        t = re.sub(pattern, " ", t, flags=re.IGNORECASE)
    # Tidy: single spaces, no empty [ ], no separators left at the ends
    t = re.sub(r"\[\s*\]", " ", t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"^(?:\s|" + _SEP + r")+|(?:\s|" + _SEP + r")+$", "", t)
    for g in groups:
        t = t.replace("\0", g, 1)
    return t if t else title


def _safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name)


def _tag_mp3(path, title, artist, track):
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    tags["TIT2"] = TIT2(encoding=3, text=title)
    tags["TPE1"] = TPE1(encoding=3, text=artist)
    tags["TPE2"] = TPE2(encoding=3, text=artist)
    tags["TRCK"] = TRCK(encoding=3, text=str(track))  # shown as "#" in Explorer
    tags.save(path, v2_version=3)


class _YTLogger:
    def __init__(self, fn):
        self._fn = fn

    def debug(self, msg):
        pass  # suppress noisy progress/debug lines

    def info(self, msg):
        self._fn(msg)

    def warning(self, msg):
        self._fn("[WARN] " + msg)

    def error(self, msg):
        self._fn("[ERROR] " + msg)


# yt-dlp format selectors for the optional video file, tried left to right.
# H.264 + AAC first so the MP4 plays everywhere (YouTube offers H.264 up to
# 1080p); any codec if not; and finally whatever single file there is.
VIDEO_FORMATS = {
    "Highest": "bv*[vcodec^=avc1]+ba[acodec^=mp4a]/bv*+ba/b",
    # Up to 720p; a video with nothing that low gets its lowest instead
    "Medium": "bv*[vcodec^=avc1][height<=720]+ba[acodec^=mp4a]/bv*[height<=720]+ba/b[height<=720]"
              "/wv*[vcodec^=avc1]+ba[acodec^=mp4a]/wv*+ba/w",
    "Lowest": "wv*[vcodec^=avc1]+ba[acodec^=mp4a]/wv*+ba/w",
}


def _add_cookies(opts, cookiefile, firefox):
    # Firefox's own cookies, read fresh each time, win over a cookies.txt file
    if firefox:
        opts["cookiesfrombrowser"] = ("firefox",)
    elif cookiefile:
        opts["cookiefile"] = cookiefile


# A Spotify playlist or album. Spotify's audio is DRM-protected, so only the
# track list is read from Spotify; each track is then found on YouTube Music.
_SPOTIFY_RE = re.compile(r"open\.spotify\.com/(?:intl-[\w-]+/)?(playlist|album)/(\w+)")
# Spotify's public embed page lists at most this many tracks
SPOTIFY_MAX = 100


def _fetch_spotify(kind, list_id, log, limit=None):
    """Entries for a Spotify playlist or album, read from its public embed
    page (no account needed), or None on failure."""
    req = urllib.request.Request(
        "https://open.spotify.com/embed/{}/{}".format(kind, list_id),
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            page = resp.read().decode("utf-8")
        data = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
                         page, re.S).group(1)
        entity = json.loads(data)["props"]["pageProps"]["state"]["data"]["entity"]
        tracks = entity["trackList"]
    except Exception as exc:
        log("[FAIL] Could not read the Spotify {}: {}".format(kind, exc))
        return None
    log("[OK] Spotify {}: {}".format(kind, entity.get("name", "")))
    if len(tracks) >= SPOTIFY_MAX and not (limit and limit <= SPOTIFY_MAX):
        log("[WARN] Spotify's public page lists only the first {} tracks; "
            "any after that are left out.".format(SPOTIFY_MAX))
    entries = [{"title": t["subtitle"] + " - " + t["title"],
                "spotify_artist": t["subtitle"], "spotify_title": t["title"]}
               for t in tracks]
    return entries[:limit] if limit else entries


def _find_on_youtube(entry, log, cookiefile=None, firefox=False):
    """The YouTube Music URL of the song best matching a Spotify entry, or
    None. Takes the first song result whose title contains the Spotify
    title, otherwise the first result."""
    query = entry["spotify_artist"].split(",")[0] + " " + entry["spotify_title"]
    opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "playlist_items": "1-5",
        "logger": _YTLogger(log),
        "js_runtimes": JS_RUNTIMES,
    }
    _add_cookies(opts, cookiefile, firefox)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info("https://music.youtube.com/search?q=" +
                                    urllib.parse.quote(query) + "#songs", download=False)
    except Exception as exc:
        log("    [FAIL] YouTube Music search failed: " + str(exc))
        return None
    results = info.get("entries") or []
    if not results:
        log("    [FAIL] Not found on YouTube Music")
        return None
    # "You & Me - Rivo Remix" -> "you & me"
    want = re.split(r"\s+-\s+|\s*\(", entry["spotify_title"])[0].strip().lower()
    best = next((r for r in results if want in (r.get("title") or "").lower()), results[0])
    log("    [MATCH] " + (best.get("title") or "") + "  (" + best["id"] + ")")
    return "https://music.youtube.com/watch?v=" + best["id"]


def _fetch_entries(url, log, cookiefile=None, limit=None, firefox=False):
    """The video list for url (one entry for a single video), or None on
    failure. limit fetches only the first that many."""
    log("[->] Fetching video list from " + url + " ...")
    if firefox:
        log("[->] Using cookies from Firefox")
    elif cookiefile:
        log("[->] Using cookies from: " + cookiefile)
    spotify = _SPOTIFY_RE.search(url)
    if spotify:
        return _fetch_spotify(spotify.group(1), spotify.group(2), log, limit)

    ydl_flat_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "logger": _YTLogger(log),
        "js_runtimes": JS_RUNTIMES,
    }
    if limit:
        ydl_flat_opts["playlist_items"] = "1-" + str(limit)
    _add_cookies(ydl_flat_opts, cookiefile, firefox)

    try:
        with yt_dlp.YoutubeDL(ydl_flat_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        log("[FAIL] Could not fetch video list: " + str(exc))
        return None
    return info.get("entries") or [info]


def _name_track(entry, idx, artist, naming):
    """(yt_title, track_artist, song_title, file_stem) for one video.
    artist is the folder name. naming picks the artist and title:
      "folder"  - the folder name, and the full video title
      "channel" - the channel name, and the full video title
      "smart"   - "Artist - Song" split from the video title; without a dash,
                  the channel name, and the title from _extract_title"""
    yt_title = entry.get("title", "track_" + str(idx))
    if "spotify_artist" in entry:
        # Spotify gives the artists and title: no rules needed
        track_artist = artist if naming == "folder" else entry["spotify_artist"]
        song_title = entry["spotify_title"]
        file_stem = _safe_filename("{:02d} - {} - {}".format(idx, track_artist, song_title))
        return yt_title, track_artist, song_title, file_stem
    channel = (entry.get("channel") or entry.get("uploader") or "").strip()
    # YouTube's auto-generated "Artist - Topic" channels
    channel = re.sub(r"\s+-\s+Topic$", "", channel) or artist
    song_title = _SMART_QUOTES_RE.sub("", yt_title).strip()
    if naming == "folder":
        track_artist = artist
    elif naming == "channel":
        track_artist = channel
    else:
        stripped = _strip_name(yt_title, artist) if artist else yt_title
        if stripped != yt_title:
            # The folder name was in the title: it is the artist, unless
            # another "Artist - Song" is left
            parts = _DASH_RE.split(stripped, 1)
            track_artist = artist
            song_title = stripped
            if len(parts) == 2:
                track_artist, song_title = parts
            track_artist = _SMART_QUOTES_RE.sub("", track_artist).strip()
            song_title = _SMART_QUOTES_RE.sub("", song_title).strip()
        else:
            parts = _DASH_RE.split(yt_title, 1)
            track_artist = _SMART_QUOTES_RE.sub("", parts[0]).strip() if len(parts) == 2 else channel
            song_title = _extract_title(yt_title)
    file_stem = _safe_filename("{:02d} - {} - {}".format(idx, track_artist, song_title))
    return yt_title, track_artist, song_title, file_stem


PREVIEW_COUNT = 5


def run_preview(url, artist, log, cookiefile=None, keep_video=False, naming="channel",
                firefox=False, limit=None):
    """Log the names and tags the first PREVIEW_COUNT videos (or the first
    limit, if fewer) would get, without downloading anything."""
    count = min(limit, PREVIEW_COUNT) if limit else PREVIEW_COUNT
    entries = _fetch_entries(url, log, cookiefile, limit=count, firefox=firefox)
    if entries is None:
        return
    log("[OK] Preview of the first {} video(s) — nothing is downloaded\n".format(len(entries)))
    for idx, entry in enumerate(entries, 1):
        yt_title, track_artist, song_title, file_stem = _name_track(entry, idx, artist, naming)
        log("[{:02d}] {}".format(idx, yt_title))
        if "spotify_artist" in entry:
            _find_on_youtube(entry, log, cookiefile, firefox)
        log("     Filename: " + file_stem + ".mp3")
        if keep_video:
            log("     Video filename: " + file_stem + ".mp4")
        # The tags _tag_mp3 writes
        log("     Title: " + song_title)
        log("     Contributing artist: " + track_artist)
        log("     Album artist: " + track_artist)
        log("     #: " + str(idx))
        log("")
    log("[DONE] Preview finished. Press Download to save these files.")


# Random pause, in seconds, between one download from YouTube and the next.
# Requests at a steady machine pace are a sign of a bot; this makes YouTube's
# "Sign in to confirm you're not a bot" check less likely, though not impossible.
PAUSE_MIN, PAUSE_MAX = 3, 10


def _random_pause(log, cancel_event=None):
    """Wait a random PAUSE_MIN-PAUSE_MAX seconds. True if cancelled meanwhile."""
    delay = random.uniform(PAUSE_MIN, PAUSE_MAX)
    log("    [WAIT] Pausing {:.0f}s ...".format(delay))
    if cancel_event:
        return cancel_event.wait(delay)
    time.sleep(delay)
    return False


def run_download(channel_url, artist, output_dir, log, cancel_event=None, cookiefile=None,
                 keep_video=False, video_quality="Highest", naming="channel", firefox=False,
                 limit=None):
    # artist is the folder name; naming is explained in _name_track; limit
    # keeps only the first that many tracks of a playlist
    if not FFMPEG:
        log("ERROR: ffmpeg not found. Cannot proceed.")
        return

    os.makedirs(output_dir, exist_ok=True)
    entries = _fetch_entries(channel_url, log, cookiefile, limit=limit, firefox=firefox)
    if entries is None:
        return
    log("[OK] Found " + str(len(entries)) + " video(s)\n")

    downloaded = False  # no pause before the first download

    def pause():
        # Pause before every download from YouTube but the first; True if aborted
        nonlocal downloaded
        if downloaded and _random_pause(log, cancel_event):
            log("[ABORTED] Download cancelled by user.")
            return True
        downloaded = True
        return False

    for idx, entry in enumerate(entries, 1):
        if cancel_event and cancel_event.is_set():
            log("[ABORTED] Download cancelled by user.")
            return

        yt_title, track_artist, song_title, file_stem = _name_track(entry, idx, artist, naming)
        out_path = os.path.join(output_dir, file_stem + ".mp3")

        log("[{:02d}/{:02d}] {}".format(idx, len(entries), yt_title))
        log("         artist -> " + track_artist)
        log("         title  -> " + song_title)
        log("         file   -> " + file_stem + ".mp3")

        video_path = os.path.join(output_dir, file_stem + ".mp4")
        need_mp3 = not os.path.exists(out_path)
        need_video = keep_video and not os.path.exists(video_path)
        if not need_mp3 and not need_video:
            log("         [SKIP] already exists\n")
            continue

        if "spotify_artist" in entry:
            video_url = _find_on_youtube(entry, log, cookiefile, firefox)
            if not video_url:
                log("")
                continue
        else:
            video_url = entry.get("url") or ("https://www.youtube.com/watch?v=" + entry["id"])

        def _progress_hook(d, _log=log, _cancel=cancel_event,
                           _done="Download finished, converting to MP3..."):
            if _cancel and _cancel.is_set():
                raise Exception("Aborted by user")
            if d["status"] == "finished":
                _log("         [OK] " + _done)
            elif d["status"] == "error":
                _log("         [FAIL] Download error")

        if need_mp3:
            ydl_dl_opts = {
                "format": "bestaudio/best",
                "ffmpeg_location": os.path.dirname(FFMPEG),
                "outtmpl": os.path.join(output_dir, file_stem + ".%(ext)s"),
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "320",
                    }
                ],
                "postprocessor_args": {"ffmpeg": ["-b:a", "320k"]},
                "quiet": True,
                "noplaylist": True,
                "logger": _YTLogger(log),
                "progress_hooks": [_progress_hook],
                "js_runtimes": JS_RUNTIMES,
            }
            _add_cookies(ydl_dl_opts, cookiefile, firefox)

            if pause():
                return
            try:
                with yt_dlp.YoutubeDL(ydl_dl_opts) as ydl:
                    ydl.download([video_url])
            except Exception as exc:
                if cancel_event and cancel_event.is_set():
                    log("[ABORTED] Download cancelled by user.")
                    return
                log("    [FAIL] Download failed: " + str(exc) + "\n")
                continue

            if os.path.exists(out_path):
                _tag_mp3(out_path, song_title, track_artist, idx)
                log("    [TAGGED] " + os.path.basename(out_path))
            else:
                log("    [WARN] expected output not found: " + out_path)

        # The video is a separate download so the MP3 above always comes from
        # the best audio stream, whatever video quality was chosen.
        if need_video:
            log("    [->] Video, " + video_quality.lower() + " quality ...")
            ydl_video_opts = {
                "format": VIDEO_FORMATS[video_quality],
                "ffmpeg_location": os.path.dirname(FFMPEG),
                "outtmpl": os.path.join(output_dir, file_stem + ".%(ext)s"),
                "merge_output_format": "mp4",
                # A single-file fallback may not be MP4; repackage it (no re-encode)
                "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
                "quiet": True,
                "noplaylist": True,
                "logger": _YTLogger(log),
                # Picture and sound arrive as separate streams, each reported here
                "progress_hooks": [lambda d: _progress_hook(d, _done="Stream downloaded")],
                "js_runtimes": JS_RUNTIMES,
            }
            _add_cookies(ydl_video_opts, cookiefile, firefox)

            if pause():
                return
            try:
                with yt_dlp.YoutubeDL(ydl_video_opts) as ydl:
                    info = ydl.extract_info(video_url)
            except Exception as exc:
                if cancel_event and cancel_event.is_set():
                    log("[ABORTED] Download cancelled by user.")
                    return
                log("    [FAIL] Video download failed: " + str(exc) + "\n")
                continue

            if os.path.exists(video_path):
                log("    [VIDEO] {} ({}p {})".format(
                    os.path.basename(video_path), info.get("height") or "?",
                    (info.get("vcodec") or "?").split(".")[0]))
            else:
                log("    [WARN] expected output not found: " + video_path)

        log("")

    log("[DONE] All done!  Files are in: " + output_dir)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("OpenYT2MP3")
        self.iconbitmap(ICON)
        self.geometry("720x620")
        self.resizable(True, True)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self._cancel = threading.Event()
        self._build_ui()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        pad = {"padx": 20, "pady": (6, 0), "sticky": "w"}
        entry_pad = {"padx": 20, "pady": (2, 6), "sticky": "ew"}

        ctk.CTkLabel(self, text="YouTube URL / Channel / Playlist, or Spotify playlist / album:").grid(row=0, **pad)
        self.url_entry = ctk.CTkEntry(self, placeholder_text="https://www.youtube.com/...")
        self.url_entry.grid(row=1, **entry_pad)
        self.url_entry.bind("<KeyRelease>", self._pick_naming)

        ctk.CTkLabel(self, text="Folder Name:").grid(row=2, **pad)
        folder_frame = ctk.CTkFrame(self, fg_color="transparent")
        folder_frame.grid(row=3, padx=20, pady=(2, 6), sticky="ew")
        folder_frame.grid_columnconfigure(0, weight=1)
        self.artist_entry = ctk.CTkEntry(folder_frame, placeholder_text="e.g. TrapNation")
        self.artist_entry.grid(row=0, column=0, sticky="ew")
        self.artist_entry.bind("<KeyRelease>", self._on_artist_change)
        # One of three ways to name each track (see run_download)
        self.naming = ctk.StringVar(value="channel")
        naming_frame = ctk.CTkFrame(folder_frame, fg_color="transparent")
        naming_frame.grid(row=1, column=0, pady=(6, 0), sticky="w")
        for col, (value, text) in enumerate([
                ("folder", "Use folder name as artist name"),
                ("channel", "Use channel name as artist"),
                ("smart", "Use smart naming")]):
            ctk.CTkRadioButton(naming_frame, text=text, variable=self.naming, value=value
                               ).grid(row=0, column=col, padx=(0, 16))

        ctk.CTkLabel(self, text="Target Folder:").grid(row=4, **pad)
        path_frame = ctk.CTkFrame(self, fg_color="transparent")
        path_frame.grid(row=5, padx=20, pady=(2, 6), sticky="ew")
        path_frame.grid_columnconfigure(0, weight=1)

        self.path_entry = ctk.CTkEntry(path_frame)
        self.path_entry.grid(row=0, column=0, sticky="ew")
        self.path_entry.insert(0, CURRENT_FOLDER)

        ctk.CTkButton(path_frame, text="Browse", width=80, command=self._browse).grid(
            row=0, column=1, padx=(8, 0)
        )

        ctk.CTkLabel(self, text="Cookies File (optional — for private/YT Music playlists):").grid(row=6, **pad)
        cookie_frame = ctk.CTkFrame(self, fg_color="transparent")
        cookie_frame.grid(row=7, padx=20, pady=(2, 6), sticky="ew")
        cookie_frame.grid_columnconfigure(0, weight=1)

        self.cookie_entry = ctk.CTkEntry(cookie_frame, placeholder_text="Path to cookies.txt ...")
        self.cookie_entry.grid(row=0, column=0, sticky="ew")

        self.cookie_browse = ctk.CTkButton(cookie_frame, text="Browse", width=80,
                                           command=self._browse_cookies)
        self.cookie_browse.grid(row=0, column=1, padx=(8, 0))

        self.firefox_cookies = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            cookie_frame, text="Use cookies from Firefox (sign in to YouTube in Firefox first)",
            variable=self.firefox_cookies, command=self._on_firefox_change
        ).grid(row=1, column=0, columnspan=2, pady=(6, 0), sticky="w")

        video_frame = ctk.CTkFrame(self, fg_color="transparent")
        video_frame.grid(row=8, padx=20, pady=(8, 0), sticky="w")
        self.keep_video = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            video_frame, text="Keep the video file(s)", variable=self.keep_video,
            command=self._on_keep_video_change
        ).grid(row=0, column=0)
        ctk.CTkLabel(video_frame, text="Video quality:").grid(row=0, column=1, padx=(24, 8))
        self.video_quality = ctk.CTkOptionMenu(
            video_frame, values=list(VIDEO_FORMATS), width=120, state="disabled"
        )
        self.video_quality.grid(row=0, column=2)

        self.limit_on = ctk.BooleanVar(value=False)
        limit_frame = ctk.CTkFrame(video_frame, fg_color="transparent")
        limit_frame.grid(row=1, column=0, columnspan=3, pady=(8, 0), sticky="w")
        ctk.CTkCheckBox(
            limit_frame, text="Only the first", width=0, variable=self.limit_on,
            command=self._on_limit_change
        ).grid(row=0, column=0)
        self.limit_entry = ctk.CTkEntry(limit_frame, width=60)
        self.limit_entry.insert(0, "10")
        self.limit_entry.configure(state="disabled")
        self.limit_entry.grid(row=0, column=1, padx=(8, 0))
        ctk.CTkLabel(limit_frame, text="tracks of a playlist").grid(row=0, column=2, padx=(8, 0))

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=9, pady=14)
        self.dl_button = ctk.CTkButton(
            btn_frame, text="Download", width=180, command=self._start_download
        )
        self.dl_button.grid(row=0, column=0, padx=(0, 10))
        self.preview_button = ctk.CTkButton(
            btn_frame, text="Preview naming", width=130, command=self._start_preview
        )
        self.preview_button.grid(row=0, column=1, padx=(0, 10))
        self.abort_button = ctk.CTkButton(
            btn_frame, text="Abort", width=100,
            fg_color="#c0392b", hover_color="#96281b",
            state="disabled", command=self._abort
        )
        self.abort_button.grid(row=0, column=2)
        ctk.CTkButton(
            btn_frame, text="About", width=100,
            fg_color="transparent", border_width=1, command=self._show_about
        ).grid(row=0, column=3, padx=(10, 0))

        ctk.CTkLabel(self, text="Log:").grid(row=10, padx=20, pady=(0, 2), sticky="w")
        self.log_box = ctk.CTkTextbox(self, state="disabled")
        self.log_box.grid(row=11, padx=20, pady=(0, 20), sticky="nsew")
        self.grid_rowconfigure(11, weight=1)

    def _default_path(self, artist):
        return os.path.join(CURRENT_FOLDER, artist) if artist else CURRENT_FOLDER

    def _on_artist_change(self, _event=None):
        artist = self.artist_entry.get().strip()
        self.path_entry.delete(0, "end")
        self.path_entry.insert(0, self._default_path(artist))
        self._pick_naming()

    def _pick_naming(self, _event=None):
        # Suggest a naming option for the URL and folder name entered; the
        # user can still choose another one afterwards
        url = self.url_entry.get().strip()
        if not url:
            return
        single = ("list=" not in url and
                  re.search(r"youtube\.com/(watch|shorts/)|youtu\.be/", url) is not None)
        if not single:
            self.naming.set("channel")
        elif self.artist_entry.get().strip():
            self.naming.set("folder")
        else:
            self.naming.set("smart")

    def _on_firefox_change(self):
        state = "disabled" if self.firefox_cookies.get() else "normal"
        self.cookie_entry.configure(state=state)
        self.cookie_browse.configure(state=state)

    def _on_limit_change(self):
        self.limit_entry.configure(state="normal" if self.limit_on.get() else "disabled")

    def _get_limit(self):
        """The track limit: None if off, 0 if not a whole number above 0."""
        if not self.limit_on.get():
            return None
        text = self.limit_entry.get().strip()
        return int(text) if text.isdigit() and int(text) > 0 else 0

    def _on_keep_video_change(self):
        self.video_quality.configure(state="normal" if self.keep_video.get() else "disabled")

    def _browse(self):
        folder = filedialog.askdirectory(initialdir=self.path_entry.get() or CURRENT_FOLDER)
        if folder:
            self.path_entry.delete(0, "end")
            self.path_entry.insert(0, folder)

    def _browse_cookies(self):
        path = filedialog.askopenfilename(
            title="Select cookies.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self.cookie_entry.delete(0, "end")
            self.cookie_entry.insert(0, path)

    def _append_log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _start_download(self):
        url = self.url_entry.get().strip()
        artist = self.artist_entry.get().strip()
        path = self.path_entry.get().strip()

        if not url:
            self._append_log("[ERROR] Please enter a YouTube URL.")
            return
        naming = self.naming.get()
        if not artist and naming == "folder":
            self._append_log("[ERROR] Please enter a folder name, or choose "
                             "another naming option.")
            return
        if not path:
            self._append_log("[ERROR] Please enter a target folder.")
            return
        limit = self._get_limit()
        if limit == 0:
            self._append_log("[ERROR] Please enter a whole number above 0 for the track limit.")
            return

        self._cancel.clear()
        self.dl_button.configure(state="disabled", text="Downloading...")
        self.preview_button.configure(state="disabled")
        self.abort_button.configure(state="normal")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        cookiefile = self.cookie_entry.get().strip() or None
        firefox = self.firefox_cookies.get()
        keep_video = self.keep_video.get()
        video_quality = self.video_quality.get()

        def worker():
            def log(msg):
                self.after(0, lambda m=msg: self._append_log(m))

            run_download(url, artist, path, log, self._cancel, cookiefile,
                         keep_video, video_quality, naming, firefox, limit)

            def reset():
                self.dl_button.configure(state="normal", text="Download")
                self.preview_button.configure(state="normal")
                self.abort_button.configure(state="disabled")

            self.after(0, reset)

        threading.Thread(target=worker, daemon=True).start()

    def _start_preview(self):
        url = self.url_entry.get().strip()
        artist = self.artist_entry.get().strip()
        if not url:
            self._append_log("[ERROR] Please enter a YouTube URL.")
            return
        naming = self.naming.get()
        if not artist and naming == "folder":
            self._append_log("[ERROR] Please enter a folder name, or choose "
                             "another naming option.")
            return
        limit = self._get_limit()
        if limit == 0:
            self._append_log("[ERROR] Please enter a whole number above 0 for the track limit.")
            return

        self.dl_button.configure(state="disabled")
        self.preview_button.configure(state="disabled", text="Previewing...")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        cookiefile = self.cookie_entry.get().strip() or None
        firefox = self.firefox_cookies.get()
        keep_video = self.keep_video.get()

        def worker():
            def log(msg):
                self.after(0, lambda m=msg: self._append_log(m))

            run_preview(url, artist, log, cookiefile, keep_video, naming, firefox, limit)

            def reset():
                self.dl_button.configure(state="normal")
                self.preview_button.configure(state="normal", text="Preview naming")

            self.after(0, reset)

        threading.Thread(target=worker, daemon=True).start()

    def _abort(self):
        self._cancel.set()
        self.abort_button.configure(state="disabled")

    def _show_about(self):
        about = ctk.CTkToplevel(self)
        about.title("About OpenYT2MP3")
        about.iconbitmap(ICON)
        about.resizable(False, False)
        about.transient(self)
        about.grid_columnconfigure(0, weight=1)

        wrap = {"wraplength": 460, "justify": "left", "anchor": "w"}
        pad = {"padx": 20, "sticky": "ew"}
        ctk.CTkLabel(about, text="OpenYT2MP3", font=ctk.CTkFont(size=18, weight="bold"),
                     anchor="w").grid(row=0, pady=(18, 4), **pad)
        ctk.CTkLabel(about, text="Download YouTube videos, playlists and channels as "
                     "tagged MP3s, MP4 videos or both. Built on yt-dlp.", **wrap).grid(row=1, pady=4, **pad)
        # The GPL asks interactive programs to carry a warranty notice.
        ctk.CTkLabel(about, text="Copyright © 2026 The OpenYT2MP3 contributors.\n"
                     "This program comes with ABSOLUTELY NO WARRANTY. It is free software, "
                     "and you are welcome to redistribute it under the terms of the GNU "
                     "General Public License, version 3 or later.", **wrap).grid(row=2, pady=4, **pad)
        link = ctk.CTkLabel(about, text=HOMEPAGE, text_color="#5dade2", cursor="hand2", anchor="w")
        link.grid(row=3, pady=4, **pad)
        link.bind("<Button-1>", lambda _e: webbrowser.open(HOMEPAGE))

        ctk.CTkFrame(about, height=2, fg_color="gray40").grid(row=4, pady=12, **pad)

        ctk.CTkLabel(about, text=DONATION_MESSAGE, **wrap).grid(row=5, pady=4, **pad)
        ctk.CTkLabel(about, text="Send Bitcoin:", anchor="w").grid(row=6, pady=(4, 0), **pad)
        # Read-only entry rather than a label so the address can be selected and copied
        address = ctk.CTkEntry(about, width=460, font=ctk.CTkFont(family="Consolas", size=13))
        address.insert(0, DONATION_ADDRESS)
        address.configure(state="readonly")
        address.grid(row=7, pady=(2, 6), **pad)

        btns = ctk.CTkFrame(about, fg_color="transparent")
        btns.grid(row=8, padx=20, pady=(6, 18), sticky="ew")
        btns.grid_columnconfigure(2, weight=1)

        def copy_address():
            self.clipboard_clear()
            self.clipboard_append(DONATION_ADDRESS)
            copy_btn.configure(text="Copied")

        copy_btn = ctk.CTkButton(btns, text="Copy address", width=120, command=copy_address)
        copy_btn.grid(row=0, column=0)
        ctk.CTkButton(btns, text="Open in wallet", width=120,
                      command=lambda: webbrowser.open("bitcoin:" + DONATION_ADDRESS)
                      ).grid(row=0, column=1, padx=(10, 0))
        ctk.CTkButton(btns, text="Close", width=90, command=about.destroy).grid(row=0, column=3)

        about.after(100, about.grab_set)  # modal; delayed so the window exists first


if __name__ == "__main__":
    app = App()
    # Optional: app.py <video or playlist url> prefills the URL box
    if len(sys.argv) > 1:
        app.url_entry.insert(0, sys.argv[1])
        app._pick_naming()
    app.mainloop()
