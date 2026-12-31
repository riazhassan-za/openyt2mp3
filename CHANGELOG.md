# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.10.0] - 2026-12-31

### Changed

- **The track number comes first in file names**: `01 - Artist - Title.mp3`
  instead of `Artist - 01 - Title.mp3`, so files sort in playlist order by
  name alone. This also applies to `download.py`. Files named the old way
  aren't recognised as already downloaded.

## [0.9.0] - 2026-12-31

### Added

- **Spotify playlists and albums.** Paste an `open.spotify.com` playlist or
  album link: the app reads the track list from Spotify's public page (no
  account needed, first 100 tracks only), finds each song on YouTube Music
  and tags it with Spotify's artists and title. Preview naming shows each
  match.
- **Only the first N tracks.** A new tickbox and number box limit a YouTube
  or Spotify playlist, channel, Mix or album to its first N tracks.

## [0.8.0] - 2026-12-31

### Added

- **Use cookies from Firefox.** A new checkbox uses the cookies of your
  Firefox, signed in to YouTube, instead of a cookies file. They are read
  fresh for every download, so they don't go stale the way an exported
  `cookies.txt` does. This gets past YouTube's "Sign in to confirm you're not
  a bot" check.

### Changed

- The executable bundles Deno 2.9.10 (was 2.9.8).

## [0.7.0] - 2026-12-29

### Added

- **Preview naming.** A new button shows, in the log, the file name and the
  tags (title, contributing artist, album artist and track number) that the
  first 5 videos would get, without downloading anything.
- **Random pauses between downloads.** The app and `download.py` wait a
  random 3–10 seconds before each download from YouTube except the first,
  making YouTube's "Sign in to confirm you're not a bot" check less likely.
  **Abort** also stops a pause.

### Changed

- **Smart naming removes the folder name from titles.** With a Folder Name
  entered, smart naming removes it from the title along with the separator
  or credit around it, so with `The Weeknd`, `The Weeknd: Party Monster`,
  `Party Monster - The Weeknd` and `Party Monster ft. The Weeknd` all become
  `Party Monster` by The Weeknd. Case, spacing and quotes don't matter.
- **Text in `( )` is kept as it is.** The title rules no longer take the text
  in round brackets as the title, so `Ethereal (Live Strings Version)` stays
  whole. This also applies to `download.py` run without a URL.

## [0.6.0] - 2026-12-20

### Added

- **An app icon**: a floppy disk, on the window, the About box and the
  executable. `tools/make-icon.ps1` draws it.

### Changed

- **Three naming options.** The **Use Folder Name as Artist Name** checkbox is
  replaced by three options, of which one is chosen:
  - **Use folder name as artist name**: the folder name and the full video
    title.
  - **Use channel name as artist**: the channel name and the full video
    title.
  - **Use smart naming**: `Artist - Song` split from the video title, or the
    channel name and the quote and bracket rules when there is no dash. It
    works the same for a single video and for a playlist.

  The app picks one as you enter the URL and Folder Name: channel name for a
  playlist, channel or Mix; for a single video, folder name if one is
  entered, otherwise smart naming.

## [0.5.1] - 2026-12-20

### Changed

- When the channel name is used as the artist, the ` - Topic` that YouTube
  adds to its auto-generated artist channels is removed, so
  `shubham - Topic` becomes `shubham`.

## [0.5.0] - 2026-12-20

### Changed

- **Artist from the YouTube channel.** The app's **Artist Name** field is now
  **Folder Name**, with a **Use Folder Name as Artist Name** checkbox. Untick
  it and each track's artist and album artist tags, and the start of its file
  name, come from the channel that uploaded it, so a mix of artists keeps
  every artist's name.
- **Playlists keep the full video titles.** In a playlist, channel or Mix,
  each track's title and file name are now the video's whole YouTube title,
  so `Ethereal (Live Strings Version)` is no longer cut down to
  `Live Strings Version`. The title rules now apply only to a single video.
- Updated yt-dlp to 2026.12.12 and yt-dlp-ejs to 0.9.0.

## [0.4.0] - 2026-11-30

### Added

- **`download.py` can keep the videos too.** `--keep-video` saves each video
  as an MP4 next to its MP3, and `--quality highest|medium|lowest` picks the
  quality, the same as the app. Run without a URL, the new `KEEP_VIDEO` and
  `VIDEO_QUALITY` settings at the top of the file do the same. `--help` now
  lists the options instead of being taken as a URL.

### Changed

- The README and the About box now present OpenYT2MP3 as a downloader for
  audio, video or both, and the README has a guide to choosing between them.

## [0.3.0] - 2026-11-30

### Added

- **Keep the video file(s).** A new option in the app also saves each video
  as an MP4 next to its MP3, at a chosen **Video quality**: Highest (usually
  1080p), Medium (best at or below 720p) or Lowest (usually 144p). Videos are
  H.264 with AAC so they play anywhere, falling back to other formats only
  when a video has no H.264. The MP3 still comes from the best audio stream
  whatever quality is chosen, and a track is only skipped once every file
  asked for exists.

## [0.2.0] - 2026-11-30

### Changed

- **The executable no longer needs Node.js installed.** It bundles Deno
  2.9.8, which yt-dlp uses to solve YouTube's JavaScript challenge, so the
  zip is about 40 MB larger. Deno solves it as fast as Node did — about
  4.4 s per video against 4.1 s. QuickJS was also tried: it is only 2 MB,
  but took about 8 s per video.

  The build downloads Deno with `fetch_deno.py`, which checks it against a
  pinned SHA-256 hash. Running from source still needs Deno or Node.js on
  your `PATH`; either is used.

## [0.1.0] - 2026-11-30

First public release, as OpenYT2MP3.

### Added

- Desktop app that downloads a video, playlist, channel or Mix as tagged
  MP3s, with an optional cookies file for private playlists. Audio comes
  from the best stream YouTube offers and is encoded at 320 kbps CBR.
- Track numbers: files are named `Artist - NN - Title.mp3` and tagged with
  their playlist position.
- Title extraction from the YouTube title: the text after ` - ` or ` – `,
  otherwise the first quoted, then bracketed text, otherwise the whole
  title. When two tracks produce the same title, the later one uses its
  full YouTube title.
- A URL passed on the command line is placed in the app's URL box.
- An **About** box with the licence notice, a link to the project and a
  Bitcoin donation address, also listed in the README. The address can be
  selected, copied with a button or opened in a wallet, so nobody has to
  retype it — a mistyped address would send donations somewhere
  unrecoverable.
- `download.py`: command-line MP3 downloader that takes a video or playlist
  URL and names files after the full video title.
- `download_video.py`: command-line downloader for a single video as MP4.

### Fixed

- Downloads failing with `HTTP Error 403: Forbidden`. yt-dlp now uses
  Node.js to solve YouTube's JavaScript challenge.
