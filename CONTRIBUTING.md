# Contributing to OpenYT2MP3

Thanks for taking a look.

## Setup

```
git clone https://github.com/riazhassan-za/openyt2mp3.git
cd openyt2mp3
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

You also need [Deno](https://deno.com/) or [Node.js](https://nodejs.org/) on
your `PATH` to run from source — see the README. Builds don't: `build.bat`
downloads a pinned Deno and bundles it.

## How the code is laid out

- `app.py` — the GUI, and the download logic it shares: `run_download`,
  title extraction (`_extract_title`), file-name cleaning and ID3 tagging.
- `download.py` — command-line MP3 downloader. It imports the helpers from
  `app.py`, so a change to the naming or tagging rules belongs there, once.
- `download_video.py` — command-line MP4 downloader.
- `app.spec` / `build.bat` — the PyInstaller build.
- `fetch_deno.py` — downloads and verifies the Deno that the build bundles.

## Testing changes

There is no test suite yet. Before opening a pull request:

- If you change title extraction, run `_extract_title` over a list of real
  YouTube titles before and after, and put the titles whose result changed
  in the pull request.
- Download at least one single video and one short playlist from source.
- If you touch `app.spec` or dependencies, run `build.bat` and start the
  built `OpenYT2MP3.exe`.

Never commit downloaded media. `.gitignore` excludes the usual audio and video
formats; check `git status` before you commit anyway.

## Code style

- Match the surrounding code.
- Comments explain *why*, not *what*.
- Keep it small — prefer the least code that solves the problem.
- No new runtime dependencies without discussion; every one lands in the
  executable.

## Dependencies

`requirements.txt` pins the versions the release is built and tested with.
yt-dlp needs updating often, because YouTube changes often. When bumping it,
download from source to confirm it works, then update the pin.

Deno is pinned by version and SHA-256 in `fetch_deno.py`. To upgrade it,
change the version and both hashes together; the zip's hash is published on
Deno's release page as `deno-x86_64-pc-windows-msvc.zip.sha256sum`. yt-dlp
requires Deno 2.3 or later.

## Reporting bugs

Please include:

- Windows version, and whether you used the exe or ran from source
- The URL (if it is public) and the full text from the log
- Your yt-dlp version (`venv\Scripts\python.exe -m yt_dlp --version`) and
  `deno --version` or `node --version` if you ran from source

## Licensing of contributions

This project is GPL-3.0-or-later. By submitting a pull request you agree your
contribution is licensed under the same terms.
