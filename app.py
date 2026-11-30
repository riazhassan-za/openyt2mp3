import os
import re
import sys
import threading
import customtkinter as ctk
from tkinter import filedialog
import static_ffmpeg
import shutil
import yt_dlp
from mutagen.id3 import ID3, TIT2, TPE1, TPE2, TRCK, ID3NoHeaderError

static_ffmpeg.add_paths()
FFMPEG = shutil.which("ffmpeg")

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

# Fallbacks when a title has no " - ": first "double-quoted" text, then
# 'single-quoted' text, then (parenthesised) text, then [bracketed] text.
# Single quotes must not touch a letter on the outside, so apostrophes
# (Can't, Kiki's) are not treated as quotes.
_DOUBLE_QUOTED_RE = re.compile("\"([^\"]+)\"|“([^”]+)”")
_SINGLE_QUOTED_RE = re.compile(r"(?<!\w)'([^']+)'(?!\w)|(?<!\w)‘([^’]+)’(?!\w)")
_PARENS_RE = re.compile(r"\(([^()]+)\)")
_SQUARE_RE = re.compile(r"\[([^\[\]]+)\]")
# " - " or " – " (en dash) separates artist from track name
_DASH_RE = re.compile(" [-–] ")


def _extract_title(yt_title):
    parts = _DASH_RE.split(yt_title, 1)
    if len(parts) == 2:
        title = parts[1].strip()
    else:
        m = (_DOUBLE_QUOTED_RE.search(yt_title) or _SINGLE_QUOTED_RE.search(yt_title)
             or _PARENS_RE.search(yt_title) or _SQUARE_RE.search(yt_title))
        title = next(g for g in m.groups() if g) if m else yt_title.strip()
    return _SMART_QUOTES_RE.sub("", title).strip()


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


def run_download(channel_url, artist, output_dir, log, cancel_event=None, cookiefile=None):
    if not FFMPEG:
        log("ERROR: ffmpeg not found. Cannot proceed.")
        return

    os.makedirs(output_dir, exist_ok=True)
    log("[->] Fetching video list from " + channel_url + " ...")
    if cookiefile:
        log("[->] Using cookies from: " + cookiefile)

    ydl_flat_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "logger": _YTLogger(log),
        # yt-dlp only enables deno by default; use Node for YouTube's JS challenges
        "js_runtimes": {"node": {}},
    }
    if cookiefile:
        ydl_flat_opts["cookiefile"] = cookiefile

    try:
        with yt_dlp.YoutubeDL(ydl_flat_opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
    except Exception as exc:
        log("[FAIL] Could not fetch video list: " + str(exc))
        return

    entries = info.get("entries") or [info]
    log("[OK] Found " + str(len(entries)) + " video(s)\n")

    used_stems = set()
    for idx, entry in enumerate(entries, 1):
        if cancel_event and cancel_event.is_set():
            log("[ABORTED] Download cancelled by user.")
            return

        video_url = entry.get("url") or ("https://www.youtube.com/watch?v=" + entry["id"])
        yt_title = entry.get("title", "track_" + str(idx))
        song_title = _extract_title(yt_title)
        file_stem = _safe_filename(artist + " - " + song_title)
        # An earlier track in this list already got that name: use the full title
        if file_stem in used_stems:
            song_title = _SMART_QUOTES_RE.sub("", yt_title).strip()
            file_stem = _safe_filename(artist + " - " + song_title)
        used_stems.add(file_stem)
        # Clashes are checked without the number; the file name includes it
        file_stem = _safe_filename("{} - {:02d} - {}".format(artist, idx, song_title))
        out_path = os.path.join(output_dir, file_stem + ".mp3")

        log("[{:02d}/{:02d}] {}".format(idx, len(entries), yt_title))
        log("         title  -> " + song_title)
        log("         file   -> " + file_stem + ".mp3")

        if os.path.exists(out_path):
            log("         [SKIP] already exists\n")
            continue

        def _progress_hook(d, _log=log, _cancel=cancel_event):
            if _cancel and _cancel.is_set():
                raise Exception("Aborted by user")
            if d["status"] == "finished":
                _log("         [OK] Download finished, converting to MP3...")
            elif d["status"] == "error":
                _log("         [FAIL] Download error")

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
            "js_runtimes": {"node": {}},
        }
        if cookiefile:
            ydl_dl_opts["cookiefile"] = cookiefile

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
            _tag_mp3(out_path, song_title, artist, idx)
            log("    [TAGGED] " + os.path.basename(out_path))
        else:
            log("    [WARN] expected output not found: " + out_path)

        log("")

    log("[DONE] All done!  Files are in: " + output_dir)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("OpenYT2MP3")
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

        ctk.CTkLabel(self, text="YouTube URL / Channel / Playlist:").grid(row=0, **pad)
        self.url_entry = ctk.CTkEntry(self, placeholder_text="https://www.youtube.com/...")
        self.url_entry.grid(row=1, **entry_pad)

        ctk.CTkLabel(self, text="Artist Name:").grid(row=2, **pad)
        self.artist_entry = ctk.CTkEntry(self, placeholder_text="e.g. TrapNation")
        self.artist_entry.grid(row=3, **entry_pad)
        self.artist_entry.bind("<KeyRelease>", self._on_artist_change)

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

        ctk.CTkButton(cookie_frame, text="Browse", width=80, command=self._browse_cookies).grid(
            row=0, column=1, padx=(8, 0)
        )

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=8, pady=14)
        self.dl_button = ctk.CTkButton(
            btn_frame, text="Download", width=180, command=self._start_download
        )
        self.dl_button.grid(row=0, column=0, padx=(0, 10))
        self.abort_button = ctk.CTkButton(
            btn_frame, text="Abort", width=100,
            fg_color="#c0392b", hover_color="#96281b",
            state="disabled", command=self._abort
        )
        self.abort_button.grid(row=0, column=1)

        ctk.CTkLabel(self, text="Log:").grid(row=9, padx=20, pady=(0, 2), sticky="w")
        self.log_box = ctk.CTkTextbox(self, state="disabled")
        self.log_box.grid(row=10, padx=20, pady=(0, 20), sticky="nsew")
        self.grid_rowconfigure(10, weight=1)

    def _default_path(self, artist):
        return os.path.join(CURRENT_FOLDER, artist) if artist else CURRENT_FOLDER

    def _on_artist_change(self, _event=None):
        artist = self.artist_entry.get().strip()
        self.path_entry.delete(0, "end")
        self.path_entry.insert(0, self._default_path(artist))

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
        if not artist:
            self._append_log("[ERROR] Please enter an artist name.")
            return
        if not path:
            self._append_log("[ERROR] Please enter a target folder.")
            return

        self._cancel.clear()
        self.dl_button.configure(state="disabled", text="Downloading...")
        self.abort_button.configure(state="normal")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        cookiefile = self.cookie_entry.get().strip() or None

        def worker():
            def log(msg):
                self.after(0, lambda m=msg: self._append_log(m))

            run_download(url, artist, path, log, self._cancel, cookiefile)

            def reset():
                self.dl_button.configure(state="normal", text="Download")
                self.abort_button.configure(state="disabled")

            self.after(0, reset)

        threading.Thread(target=worker, daemon=True).start()

    def _abort(self):
        self._cancel.set()
        self.abort_button.configure(state="disabled")


if __name__ == "__main__":
    app = App()
    # Optional: app.py <video or playlist url> prefills the URL box
    if len(sys.argv) > 1:
        app.url_entry.insert(0, sys.argv[1])
    app.mainloop()
