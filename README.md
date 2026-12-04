# Clip Fetch

A small web app: paste a YouTube link, choose quality, download.

## Run
1. Install Python 3.9+ and **ffmpeg** (needed to merge video+audio and make MP3s)
   - macOS: `brew install ffmpeg`
   - Ubuntu: `sudo apt install ffmpeg`
   - Windows: `winget install ffmpeg`
2. In this folder:
   ```
   pip install -r requirements.txt
   python app.py
   ```
3. Open http://127.0.0.1:5000

## Notes
- Keep yt-dlp current (`pip install -U yt-dlp`); YouTube changes often and old versions break.
- Only downloads single videos (playlists are ignored) from YouTube hosts.
- Files are stored temporarily on the server and deleted after the download finishes.
- If you deploy this publicly, add rate limiting and auth. Open downloaders get abused and can get your server IP blocked.
- Use only for videos you own or have permission to save.
