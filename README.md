# YouRip | YT Media Converter

A local web app for saving YouTube videos as MP3 audio or MP4 video. Paste a link, choose a format and quality, watch download progress, and save the finished file from your browser.

**Live demo:** a hosted, *simulated* version of the interface is described in [Live demo](#live-demo). It never downloads, converts, or processes any media.
<!-- After the first Vercel deploy, add a badge here, for example:
[![Live demo](https://img.shields.io/badge/live%20demo-simulated-f65a5a)](https://YOUR-PROJECT.vercel.app)
-->

![YouRip live demo, desktop](docs/screenshots/demo-desktop.png)

Built with Next.js, React, FastAPI, yt-dlp, and FFmpeg. The interface and converter run on your own computer.

## Quick start

Install the prerequisites for your system (see below), then clone the repository and start it from the repository folder:

```sh
git clone https://github.com/ztxv/yt-media-converter.git
cd yt-media-converter
npm start
```

If you downloaded a ZIP instead, extract it and run `npm start` inside the extracted folder (the one that contains `package.json`).

The launcher creates an isolated Python environment, installs the project dependencies on first launch, and starts both servers. Open **[http://127.0.0.1:3000](http://127.0.0.1:3000)** when the terminal says YouRip is ready. If that port is busy, the launcher selects another available port—use the link printed in your terminal.

Press **Ctrl+C** in that terminal to stop both servers. Future launches use the same command and reuse installed dependencies. An internet connection is required for initial setup and YouTube downloads.

### macOS

Install [Homebrew](https://brew.sh/) if needed, then:

```sh
brew install node python ffmpeg
```

Then follow the Quick start commands above. No Python environment activation or second terminal is required.

### Windows

Install Node.js 22 or newer, Python 3.10 or newer, and FFmpeg. With Windows Package Manager:

```powershell
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Python.Python.3.13 -e
winget install --id Gyan.FFmpeg -e
```

Reopen PowerShell after installation, navigate to the repository folder, and run `npm start`. In PowerShell you can use `npm.cmd start`. The launcher supports the Windows Python launcher (`py`) as well as `python`.

The launcher checks **both FFmpeg and FFprobe**. It searches PATH, the repository's `bin` and `ffmpeg/bin` folders, then standard locations including WinGet Links and versioned Gyan.FFmpeg package folders. On macOS and Linux it also checks Homebrew and common system directories. It only changes the launcher's process environment. To override discovery, point `YOURIP_FFMPEG_DIR` at the directory containing both binaries. For example, if you extracted them to `C:\ffmpeg\bin`, run these commands in the same PowerShell session.

```powershell
$env:YOURIP_FFMPEG_DIR = 'C:\ffmpeg\bin'
npm.cmd start
```

### Linux

Install Node.js 22 or newer, Python 3.10 or newer with its `venv` support, and FFmpeg using your distribution's packages or the projects' official installers. Then run `npm start` from the repository folder.

## Features

- Convert a single YouTube video to MP3 or MP4, including short links and Shorts links.
- Choose MP3 bitrate (128, 192, or 320 kbps) or an MP4 resolution cap (480p, 720p, or 1080p).
- See actual transfer progress while yt-dlp downloads each media stream; post-processing shows a separate preparation state.
- Queue up to five waiting videos while a conversion runs.
- Drag links onto the page, or paste into the input and select **Convert**.
- See titles and thumbnails when YouTube metadata is available.
- Enable automatic downloads and choose an accent color in Settings.
- Download recent results again during the current session.

Recent downloads are kept in browser memory, with a limit of ten results and a 300 MB budget for older results. Refreshing the page clears the queue, history, and settings. Playlist downloads and saved libraries are not implemented. Output quality depends on what the source video provides.

## MP3 metadata and artwork

Paste or drop a single supported link. In the local app, review the title and artist, expand **Album, release year and more** for the remaining fields, or select **Convert** immediately. A lookup failure does not block conversion. Each queued job keeps its edits, including fields you clear. **Settings → MP3 metadata** controls tags, thumbnail embedding and title cleanup for the session. All three start enabled. **Remove** skips the picture for one conversion.

- YouRip previews selected yt-dlp music fields and reads the download's temporary info JSON again before delivery. Structured track and artist credits take priority. Fields marked **Suggested** come from the video title. The uploader, channel, upload date and playlist do not supply missing music credits.
- A single spaced dash with a short artist prefix can suggest an artist and title. Multiple separators, ordinary hyphenated words and common non-music headings stay intact. Cleanup removes trailing bracketed labels such as `(Official Audio)`, `[Official Music Video]`, `(Lyrics)` and `(Visualizer)`. It keeps credits and version labels such as live, remix, demo, acoustic and unreleased. Check suggestions, especially on non-music videos.
- Mutagen writes Unicode ID3v2.3 title, artist, album, album artist, genre, year, track and disc directly into a staged copy of the MP3. Multiple artists share a text field. A valid music release date can include month and day if the year is unchanged. Premiere timestamps are excluded. Players may only display the year. Duration comes from the audio itself. No source URL or separate JSON file is included in the download.
- The picture is a YouTube video thumbnail. Its resolution can differ from the preview. Only fixed YouTube image locations for the validated video ID are tried, without redirects. Pillow checks JPEG, PNG or WebP input (4 MiB, 64–4096 pixels per side, 10 megapixels maximum) and makes a JPEG front cover up to 1000 pixels per side and 1 MiB. If unavailable, the MP3 can still be saved.
- **Tags verified** and **Artwork verified** mean the written frames were read back and compared before delivery. A verification failure leaves the original conversion available with a warning. Disabling metadata also disables artwork and removes MP3 ID3 tags. No additional audio encoding is performed.
- MP4 video keeps the existing conversion path. No other audio formats, local uploads, custom picture uploads or external music databases are supported. The hosted simulation does not run the editor or produce tagged files.

### Checking a download

Run `npm test` after setup. Tests use synthetic audio, a loopback fixture, yt-dlp, FFmpeg and FFprobe. They check tag values and cover streams after renaming and compare encoded audio hashes before and after tagging. To inspect your own authorized download with FFprobe on PATH, run the following command and look for the expected format tags and a stream with `attached_pic` set to 1 when a cover is included.

```sh
ffprobe -v error -show_format -show_streams -of json "your-file.mp3"
```

## Updating the downloader

YouTube changes regularly. If previously working videos stop converting, stop the app and run:

```sh
npm run update:downloader
npm start
```

This updates yt-dlp and its supporting packages inside the project's Python environment. It does not change your system Python packages.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `npm` is not found | Install Node.js 22 or newer and reopen the terminal. |
| Python is missing or too old | Install Python 3.10 or newer. On macOS, run `brew install python`. |
| FFmpeg is missing | Check that both ffmpeg and ffprobe run. Restart VS Code after a PATH change or set YOURIP_FFMPEG_DIR as described above. |
| The app opens on a different port | Another app is using the usual port. Open the exact link printed by the launcher. |
| Conversion fails | Read the converter error in the terminal, try a public video, and update the downloader. Private, age-restricted, region-restricted, and sign-in-required videos may not work. |
| A long video fails | Downloads are limited to 250 MB where the source reports its size; conversions time out after ten minutes. Try a shorter video. |
| Dependencies need a fresh install | Stop the app, delete `.venv` and `.local-state` from the repository folder, then run `npm start`. |

## Development

```sh
npm start                  # Install dependencies if needed and run both servers
npm run check              # TypeScript and ESLint checks (after initial setup)
npm test                   # Run converter regression tests (after initial setup)
npm run build              # Verify the frontend production build
npm run update:downloader  # Update the YouTube extraction engine
npm run dev:demo           # Run the simulated demo locally (no backend needed)
npm run build:demo         # Build and verify the static demo (see Live demo)
```

The local launcher binds both services to `127.0.0.1`. Next.js serves the interface on port 3000 and forwards conversion requests to FastAPI on port 8000 by default; occupied ports are skipped automatically. The browser uses the same origin for API calls, so no private IP address or CORS configuration is required.

The backend reports download-job progress, streams the finished MP3 or MP4, and removes its temporary files after delivery. It uses the project's Python environment for yt-dlp and the installed Node.js runtime for YouTube's JavaScript challenges. Fonts are local system fonts, so building the interface does not fetch Google Fonts.

```text
yt-media-converter/
├── scripts/dev.mjs       # Setup, startup, readiness checks, and shutdown
├── yourip-frontend/      # Next.js interface and API forwarding (also builds the demo)
├── yourip-backend/       # FastAPI converter and Python dependencies
├── docs/                 # Demo deployment guide and screenshots
├── package.json          # Commands run from the repository root
└── README.md
```

## Live demo

The demo is the same interface with a simulated converter built into the browser bundle. It shows believable titles and progress for a few sample links, honors the five-item queue, and shows error states, but **no file is ever created** and nothing is downloaded, converted, or sent to YouTube. Pressing Download explains that you need to run YouRip locally.

It is a separate, static build that contains none of the converter: no yt-dlp, FFmpeg, FastAPI backend, or API routes. The build fails if any of those appear in its output. To run or deploy it:

```sh
npm run dev:demo      # local demo with hot reload
npm run build:demo    # static export in yourip-frontend/out, plus a safety check
```

See [docs/vercel-demo.md](docs/vercel-demo.md) for the exact Vercel settings and how the demo is kept separate from the real app.

![YouRip live demo, mobile](docs/screenshots/demo-mobile.png)

## Link previews

Pasting the demo's address into iMessage, Slack, Discord, X, or LinkedIn shows a branded card (`yourip-frontend/public/og-image.png`, 1200×630) with the title and description. The tags live in [`yourip-frontend/src/app/layout.tsx`](yourip-frontend/src/app/layout.tsx) (Next.js metadata API) and are written into the static HTML at build time, which is what link-preview crawlers read because they do not run JavaScript. The icons and `manifest.webmanifest` are in `yourip-frontend/public/`.

- **Absolute URLs:** `og:image`, `og:url`, `twitter:image`, and the canonical link must be absolute `https` URLs. They resolve against `SITE_URL` at the top of `layout.tsx` (currently `https://yt-media-converter.vercel.app`); change that one constant if the domain changes. The manifest uses only root-relative paths, so it needs no edit.
- **Re-render the card:** the source is [`yourip-frontend/scripts/og-image.html`](yourip-frontend/scripts/og-image.html). Its header comment has the one-line Playwright command; fonts load from `node_modules`, so run `npm ci` in `yourip-frontend` first.
- **Demo only:** the demo is deliberately `noindex`, so search engines will not list it; link previews still work.
- **Caching:** messaging apps cache a preview per URL. After a deploy, share the link with a throwaway ending such as `?v=2` to see the new card straight away. Slack, Discord, X, and LinkedIn also have link-preview debuggers or refresh tools if they keep showing an old card.

Use YouRip for content you own or have permission to download.

Interface assets use [Lucide icons](https://lucide.dev/) (ISC), [shadcn/ui components](https://ui.shadcn.com/) (MIT) built on [Radix Primitives](https://www.radix-ui.com/primitives) (MIT), and [Motion for React](https://motion.dev/docs/react) (MIT).
