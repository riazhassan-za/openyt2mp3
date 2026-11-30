# Security Policy

## Supported versions

Only the latest release gets fixes. This is a spare-time project with no
backport branches.

## Reporting a vulnerability

**Do not open a public issue for a security problem.**

Use GitHub's private vulnerability reporting: go to the **Security** tab and
choose **Report a vulnerability**.

If that option is not visible, open a normal issue saying only that you have a
security report and would like a private channel — **without any details**.

A useful report includes what an attacker can achieve, the versions affected,
whether it applies to the prebuilt executable or a source install, and steps
to reproduce.

## What to expect

No response-time guarantee is offered. You can expect an acknowledgement, an
honest assessment of whether the issue is in scope, and credit in the release
notes when a fix ships unless you prefer otherwise.

## Things to know

- **Cookies files are credentials.** A `cookies.txt` exported from your
  browser can sign in to your Google account. OpenYT2MP3 only passes it to
  yt-dlp and never stores or uploads it, but keep the file private, delete it
  when you are done, and never commit it (`.gitignore` excludes
  `cookies*.txt`).
- **Downloads run third-party code.** yt-dlp runs YouTube's JavaScript
  challenge in Deno (bundled in the executable) or Node.js to obtain audio.
  The bundled Deno is a pinned release whose SHA-256 is checked at build
  time. Problems in yt-dlp, Deno, Node.js or ffmpeg
  should be reported to those projects.
- **File names come from video titles.** Characters that are not allowed in
  Windows file names are replaced before anything is written. A title that
  still causes a file to be written outside the chosen folder would be a
  security bug — please report it.
