<img src="assets/icon.png" alt="OpenYT2MP3 icon" width="128">

# OpenYT2MP3

**A YouTube downloader for Windows. Save music as tagged MP3s, and keep the
videos as MP4s too when you want them.**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform: Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0078D6.svg)](#requirements)

OpenYT2MP3 is a small desktop app built on [yt-dlp](https://github.com/yt-dlp/yt-dlp).
Paste a link to a video, playlist, channel or Mix, and choose what you need:

- **Audio only** — every video becomes a 320 kbps MP3 with clean tags: title,
  artist, album artist and track number.
- **Audio + video** — tick **Keep the video file(s)** and each video is also
  saved as an MP4, at the highest, medium or lowest quality available.

![OpenYT2MP3 after downloading a playlist with the videos](screenshots/app-download.png)

*A playlist downloaded as MP3s with the videos kept at medium quality, each
file numbered in playlist order.*

## Features

- **Videos, playlists, channels and Mixes** — one link downloads them all
- **Spotify playlists and albums** — each track is found on YouTube Music and
  tagged with Spotify's artist and title
- **MP3s ready for your music library** — tagged, and numbered in playlist
  order so players and Explorer sort them correctly
- **MP4 video at the quality you choose** — Highest (usually 1080p), Medium
  (up to 720p) or Lowest (usually 144p), in H.264 so it plays almost anywhere
- **Picks up where it left off** — files you already have are skipped, so an
  interrupted download resumes, and ticking **Keep the video file(s)** later
  adds just the missing videos
- **Nothing to install** — ffmpeg and the JavaScript runtime YouTube now
  requires are bundled in the executable
- **Command-line versions** for scripting, including video-only downloads
- **Free and open source** — no ads, no subscription, no telemetry

## Choose what you download

| You want | In the app | You get, per video |
| --- | --- | --- |
| Music for your library | Leave **Keep the video file(s)** unticked | `Artist - 01 - Title.mp3` |
| The music and the video | Tick **Keep the video file(s)** and pick a **Video quality** | `Artist - 01 - Title.mp3` and `Artist - 01 - Title.mp4` |
| Just the video | Use [`download_video.py`](#download_videopy--video-only) | `Title.mp4` |

The MP3 is identical either way: keeping the video never lowers its audio
quality.

## Before you use it

Downloading from YouTube may break
[YouTube's Terms of Service](https://www.youtube.com/t/terms), and downloading
copyrighted material you do not have the rights to may be illegal where you
live. This tool is meant for content you own, content in the public domain or
under a licence that allows downloading, and other uses permitted by law. You
are responsible for how you use it.

## Requirements

- **Windows 10 or 11, 64-bit.** Other platforms are untested.

That is all the prebuilt executable needs. YouTube now requires a JavaScript
challenge to be solved before it will serve audio or video, and the executable
bundles [Deno](https://deno.com/) to do it.

To run from source you also need:

- **Python 3.14** (earlier 3.x versions are likely to work but are untested)
- **[Deno](https://deno.com/)** or **[Node.js](https://nodejs.org/)** 22 or
  later on your `PATH`. Without one, downloads fail with
  `HTTP Error 403: Forbidden`.

ffmpeg is downloaded and bundled automatically by
[static-ffmpeg](https://github.com/zackees/static_ffmpeg); you do not need to
install it.

## Using the app

Download `OpenYT2MP3-x64.zip` from the
[latest release](https://github.com/riazhassan-za/openyt2mp3/releases/latest),
unzip it anywhere and run `OpenYT2MP3\OpenYT2MP3.exe` (or `python app.py` from
source). Then fill in:

<img src="screenshots/app.png" alt="The OpenYT2MP3 window, ready to download a playlist with the videos" width="560">

| Field | |
| --- | --- |
| **YouTube URL / Channel / Playlist, or Spotify playlist / album** | A single video, a playlist, a channel or a Mix, or a Spotify playlist or album — see [Spotify playlists and albums](#spotify-playlists-and-albums) |
| **Folder Name** | Names the default target folder |
| **Naming** | How each track's artist and title are chosen — see [File names](#file-names) |
| **Target Folder** | Defaults to a folder named after the folder name, next to the app |
| **Cookies File** | Optional. A `cookies.txt` exported from your browser, for private or YouTube Music playlists |
| **Use cookies from Firefox** | Optional. Uses the cookies of your Firefox, signed in to YouTube, instead of a cookies file — read fresh for every download, so they don't go stale |
| **Keep the video file(s)** | Optional. Also saves each video as an MP4 next to its MP3 |
| **Video quality** | Highest, Medium or Lowest — used when **Keep the video file(s)** is ticked |
| **Only the first N tracks of a playlist** | Optional. Downloads only the first N tracks of a YouTube or Spotify playlist, channel, Mix or album |

Press **Preview naming** to check the names first: the log shows the file
name and the tags (title, contributing artist, album artist and track number)
that the first 5 videos would get, without downloading anything.

<img src="screenshots/app-preview.png" alt="OpenYT2MP3 after Preview naming, showing the file name and tags for each video" width="560">

Press **Download**. Progress appears in the log; **Abort** stops the download
in progress and skips the rest.

A URL passed on the command line is placed in the URL box for you:

```
OpenYT2MP3.exe "https://www.youtube.com/playlist?list=..."
```

Always quote the URL — YouTube links contain `&`, which PowerShell and
`cmd` otherwise treat as the end of the command.

### Audio quality

Each MP3 is made from the best audio stream YouTube offers for that video. For
music this is usually Opus or AAC at about 130–160 kbps. It is then converted
to a constant-bitrate 320 kbps MP3.

The 320 kbps does not make the audio better than its source; nothing can
restore detail YouTube has already removed. Converting from one lossy format
to another always costs a little quality, and the high bitrate keeps that
loss as small as possible. The price is files roughly twice the size the
source would need.

### Video quality

| Quality | What you get |
| --- | --- |
| **Highest** | The best available — usually 1080p |
| **Medium** | The best at or below 720p |
| **Lowest** | The smallest available — usually 144p |

Videos are saved as H.264 with AAC sound in an MP4, which plays on almost
anything. YouTube offers H.264 up to 1080p, so Highest stops there when it
can; 1440p and 4K exist only in newer formats some players cannot open. If a
video has no H.264, the nearest match in another format is used instead, and
if it has nothing at or below 720p, Medium takes its lowest.

Video files are larger than MP3s, and how much larger depends on the video.
At Medium, a 2½-minute violin cover came to 12 MB, while the busy
visualiser videos in the screenshot above came to 50–120 MB each; their MP3s
were 5–11 MB.

The video is downloaded separately from the MP3, so the MP3 always comes from
the best audio stream, whatever video quality you choose.

### Spotify playlists and albums

Paste an `open.spotify.com/playlist/…` or `open.spotify.com/album/…` link.
Spotify's own audio is copy-protected, so the app reads only the track list
from Spotify's public page — no Spotify account needed — and finds each song
on YouTube Music. The log shows the match as `[MATCH] Song title (video id)`;
press **Preview naming** to check the matches for the first 5 tracks before
downloading.

- Spotify's artists and title are used, so
  `Disclosure, Rivo, Eliza Doolittle - 01 - You & Me - Rivo Remix.mp3`.
  **Use folder name as artist name** still uses the folder name as the
  artist.
- Spotify's public page lists only the **first 100 tracks** of a playlist; the
  log warns when a playlist may be longer.
- The match is the first YouTube Music song whose title contains the Spotify
  title. Now and then that is a different version — a remix, a live take or
  a cover.
- Each track needs a YouTube Music search as well as the download, so the bot
  check is more likely; **Use cookies from Firefox** helps.
- A kept video is the YouTube Music upload, often a still picture.

### File names

Files are named `Artist - NN - Title.mp3` (and `.mp4` for a kept video), where
`NN` is the track's position in the playlist (`01`, `02`, … `100`). The same
number is written to the MP3's track number tag, so players and Explorer's `#`
column sort in playlist order.

`Artist` goes in the artist and album artist tags and `Title` in the title
tag. Choose one of three ways to set them:

| Option | Artist | Title |
| --- | --- | --- |
| **Use folder name as artist name** | The Folder Name | The full video title |
| **Use channel name as artist** | The channel that uploaded the video, without YouTube's ` - Topic` | The full video title |
| **Use smart naming** | The text before the first ` - ` or ` – ` in the title, otherwise the channel name | The rules below |

The app picks an option as you enter the URL and Folder Name: channel name
for a playlist, channel or Mix; for a single video, folder name if you have
entered one, otherwise smart naming. You can choose another option before
pressing **Download**.

With smart naming and a Folder Name entered, the folder name is first removed
from the title wherever it appears, with the separator or credit around it.
Case, spacing and quotes around the name don't matter. With Folder Name
`The Weeknd`:

| YouTube title | Artist | Title |
| --- | --- | --- |
| `The Weeknd - Party Monster`, `The Weeknd: Party Monster`, `THE WEEKND \| Party Monster` | The Weeknd | Party Monster |
| `Party Monster - The Weeknd`, `Party Monster by The Weeknd`, `Party Monster [ft. The Weeknd]` | The Weeknd | Party Monster |
| `Daft Punk - I Feel It Coming ft. The Weeknd` | Daft Punk | I Feel It Coming |

Separators can be `-` `–` `—` `:` `|` `~` `•` `·` `/` `\` `,`, alone or
doubled. Credits can be `ft.`, `feat.`, `featuring`, `with`, `by`, `x`, `&` or
`vs`. When the name is removed, the folder name is the artist unless another
`Artist - Song` is left, and the rest of the title is kept as it is.

Otherwise, smart naming takes the title from the YouTube title by the first
rule that matches:

1. The text after the first ` - ` or ` – ` (`Artist - Song` → `Song`)
2. The first text in double quotes (`Bridgerton “Enchanted”` → `Enchanted`)
3. The first text in single quotes (`'A Thousand Years' Live` → `A Thousand Years`).
   Apostrophes inside words, as in `Can't`, do not count.
4. The first text in `[ ]`
5. Otherwise, the whole title

Text in `( )` is always kept as it is, so `Ethereal (Live Strings Version)`
stays whole, and a folder name inside `( )` is not removed.

A track is skipped once every file you asked for exists, so an interrupted
download can be resumed by running it again. Because the track number is part
of the name, this only works while the playlist order stays the same —
YouTube Mixes are reshuffled every time they are loaded.

## Command-line scripts

### `download.py` — MP3s, and optionally MP4s, without the window

```
python download.py "https://www.youtube.com/playlist?list=..."
python download.py "https://www.youtube.com/watch?v=..." --keep-video --quality medium
```

Given a URL, it downloads the video or the whole playlist into `output\`. Files
are named after the full video title, the artist tag is the channel name, and
the track number tag is the playlist position.

| Option | |
| --- | --- |
| `--keep-video` | Also save each video as an MP4 next to its MP3 |
| `--quality highest\|medium\|lowest` | Video quality for `--keep-video`, as in the app (default: highest) |

Run without a URL, it uses the `CHANNEL_URL`, `ARTIST`, `KEEP_VIDEO` and
`VIDEO_QUALITY` settings at the top of the file, downloads the first 50
tracks, and names files with the same rules as the app. `--help` lists the
options.

### `download_video.py` — video only

```
python download_video.py "https://www.youtube.com/watch?v=..." [output_dir]
```

Downloads a single video as an MP4 at the best available resolution into
`video_output\` (or `output_dir`), preferring H.264 so the file plays
everywhere, with a `.info.json` metadata file alongside it. No MP3 is made.

## Running from source

```
git clone https://github.com/riazhassan-za/openyt2mp3.git
cd openyt2mp3
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe app.py
```

## Building the executable

```
venv\Scripts\python.exe -m pip install -r requirements-build.txt
build.bat
```

`build.bat` first runs `fetch_deno.py`, which downloads a pinned Deno release
into `vendor\deno` and checks it against a pinned SHA-256 hash. It then runs
PyInstaller with `app.spec` to produce `dist\OpenYT2MP3\OpenYT2MP3.exe`, and
zips that folder into `openyt2mp3.zip`. ffmpeg and Deno are bundled into the
build.

## Troubleshooting

- **`HTTP Error 403: Forbidden` on every track** — yt-dlp is probably out of
  date; YouTube changes often. Check for a newer release, or from source
  update with `venv\Scripts\python.exe -m pip install -U "yt-dlp[default]"`.
  From source, also check that Deno or Node.js is on your `PATH`.
- **`Sign in to confirm you're not a bot`** — YouTube has flagged your
  internet connection, usually after a lot of downloading. To make this less
  likely, the app waits a random 3–10 seconds between downloads, so a
  100-track playlist takes about 11 minutes longer. If it happens anyway,
  wait a few hours, change your IP address, or sign in to YouTube in Firefox
  and tick **Use cookies from Firefox**. A spare Google account is safer:
  YouTube can restrict an account it sees downloading a lot. An exported
  cookies file also works, but YouTube soon replaces the cookies in a browser
  you keep using, so export it from a private window and close that window
  straight after.
- **A private or YouTube Music playlist finds no videos** — supply a cookies
  file from a browser where you are signed in.
- **A kept video won't play** — it was probably a video with no H.264 version,
  saved as VP9 or AV1 instead. [VLC](https://www.videolan.org/) plays these.

## Donate

Tired of being ripped off for basic software that should be free? Send
donations to help fund ad-free/subs-free software for great justice.

Send Bitcoin:

[`bc1q7qlhmvzuux2jpd85k8pwczhldtl4s4ptvh3crv`](bitcoin:bc1q7qlhmvzuux2jpd85k8pwczhldtl4s4ptvh3crv)

The same address is under **About** in the app, with buttons to copy it or
open it in your Bitcoin wallet.

<img src="screenshots/about.png" alt="The About box, with the donation address" width="420">

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: see
[SECURITY.md](SECURITY.md).

## Licence

Copyright © 2026 The OpenYT2MP3 contributors.

OpenYT2MP3 is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version. See [LICENSE](LICENSE).

It builds on [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense),
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT),
[Mutagen](https://github.com/quodlibet/mutagen) (GPL-2.0-or-later),
[static-ffmpeg](https://github.com/zackees/static_ffmpeg) (MIT),
[FFmpeg](https://ffmpeg.org/) (LGPL/GPL) and [Deno](https://deno.com/) (MIT,
licence included in the executable as `_internal\deno\LICENSE.md`).
