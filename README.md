# ClipDrop

Personal local website for saving your own or permission-cleared videos and audio. Paste a direct public YouTube video, Short, Instagram Reel or video post link. After the preview loads, choose MP4 or MP3 and click Download.

## Mac
Download the repository ZIP, extract it and open Terminal in the extracted folder. Run

```sh
bash start.command
```

The launcher checks Python 3, yt-dlp, FFmpeg and Deno. If needed, install [Homebrew](https://brew.sh) first. Confirm the missing packages when prompted. Your browser opens [ClipDrop](http://127.0.0.1:8787/). Leave Terminal open and press Ctrl+C to stop.

## Other systems
Install Python 3.10+, current yt-dlp with its default dependencies and EJS, Deno and FFmpeg with libx264 and libmp3lame on PATH. Run `python3 app.py`. Opening index.html alone or using GitHub Pages cannot run the backend.

## Limits
- Localhost only. The browser loads thumbnails from the source CDN. The backend contacts the source platform and removes its temporary files after the request.
- Use only where permitted by the platform and rights holder. No login cookies or private content. Public links can still be blocked. On Mac try `brew upgrade yt-dlp deno` if extraction stops working.
- First item only. MP4 prefers up to 1080p, with a source fallback. MP3 uses 192 kbps and requires audio. Large videos need free disk space and browser memory. Keep the tab open during conversion.
- Optional browser test with Playwright and Chromium installed: `python3 test_local.py`. It replaces the platform extractor with a generated silent test clip and uses real FFmpeg and browser downloads.
