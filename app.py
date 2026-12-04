import hmac, os, re, shutil, tempfile, threading, time, uuid
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, request, send_file, send_from_directory
import yt_dlp

app = Flask(__name__, static_folder="static")

ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com",
                 "music.youtube.com", "youtu.be"}
MAX_MINUTES = int(os.environ.get("MAX_MINUTES", "60"))  # refuse very long videos
SLOTS = threading.BoundedSemaphore(int(os.environ.get("MAX_JOBS", "2")))
TTL = 15 * 60  # seconds before an unfetched file is deleted

PROXY_URL = os.environ.get("PROXY_URL")            # e.g. http://user:pass@host:port
COOKIES_SRC = os.environ.get("COOKIES_FILE")       # e.g. /etc/secrets/cookies.txt
COOKIES = None
if COOKIES_SRC and os.path.exists(COOKIES_SRC):    # copy: yt-dlp wants a writable file
    COOKIES = os.path.join(tempfile.gettempdir(), "yt_cookies.txt")
    shutil.copyfile(COOKIES_SRC, COOKIES)


def base_opts():
    o = {"quiet": True, "noplaylist": True,
         "js_runtimes": {"node": {}}}   # JS runtime for YouTube challenges
    clients = os.environ.get("YT_PLAYER_CLIENTS")  # optional, e.g. "default,tv"
    if clients:
        o["extractor_args"] = {"youtube": {"player_client": clients.split(",")}}
    if PROXY_URL:
        o["proxy"] = PROXY_URL
    if COOKIES:
        o["cookiefile"] = COOKIES
    return o


# token -> (folder, file path, download name, created_at)
READY = {}
LOCK = threading.Lock()


@app.before_request
def require_password():
    pw = os.environ.get("APP_PASSWORD")
    if not pw:
        return  # no password set (local use)
    a = request.authorization
    if not a or not hmac.compare_digest((a.password or "").encode(), pw.encode()):
        return Response("Password required", 401,
                        {"WWW-Authenticate": 'Basic realm="Clip Fetch"'})


def sweep():
    now = time.time()
    with LOCK:
        for t in [t for t, v in READY.items() if now - v[3] > TTL]:
            shutil.rmtree(READY.pop(t)[0], ignore_errors=True)


def valid_url(url: str) -> bool:
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme in ("http", "https") and p.hostname in ALLOWED_HOSTS


def friendly(err: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(err))
    print("yt-dlp error:", msg, flush=True)   # full error shows in Render > Logs
    if "ffmpeg" in msg.lower():
        return "ffmpeg is not installed on the server, so MP3 conversion failed."
    if "confirm you" in msg.lower() and "bot" in msg.lower():
        return "YouTube is blocking this server right now. Try again later."
    if "Private video" in msg or "Sign in" in msg:
        return "This video is private or needs a sign-in."
    if "unavailable" in msg.lower():
        return "This video is unavailable."
    return msg.replace("ERROR: ", "")[:300]


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/api/info")
def info():
    url = (request.json or {}).get("url", "").strip()
    if not valid_url(url):
        return jsonify(error="Paste a full YouTube link, like https://youtu.be/…"), 400
    try:
        with yt_dlp.YoutubeDL({**base_opts(), "skip_download": True}) as ydl:
            d = ydl.extract_info(url, download=False)
    except Exception as e:
        return jsonify(error=friendly(e)), 422
    if (d.get("duration") or 0) > MAX_MINUTES * 60:
        return jsonify(error=f"Videos longer than {MAX_MINUTES} minutes are not allowed."), 422
    return jsonify(title=d.get("title"), channel=d.get("uploader"),
                   duration=d.get("duration"), thumbnail=d.get("thumbnail"))


@app.post("/api/prepare")
def prepare():
    body = request.json or {}
    url, fmt = body.get("url", "").strip(), body.get("format", "mp3")
    if not valid_url(url):
        return jsonify(error="Invalid YouTube link."), 400

    sweep()
    if not SLOTS.acquire(blocking=False):
        return jsonify(error="The server is busy with other downloads. Try again in a minute."), 429
    folder = None
    try:
        folder = tempfile.mkdtemp(prefix="ytdl_")
        opts = {**base_opts(),
                "outtmpl": os.path.join(folder, "%(title).120B.%(ext)s")}
        if fmt == "m4a":   # original audio stream, no conversion, no ffmpeg needed
            opts["format"] = "bestaudio[ext=m4a]/bestaudio"
        else:              # mp3 at 192 kbps (needs ffmpeg)
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                       "preferredcodec": "mp3", "preferredquality": "192"}]
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        name = os.listdir(folder)[0]
    except Exception as e:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)
        return jsonify(error=friendly(e)), 422
    finally:
        SLOTS.release()

    token = uuid.uuid4().hex
    with LOCK:
        READY[token] = (folder, os.path.join(folder, name), name, time.time())
    return jsonify(token=token, filename=name)


@app.get("/api/file/<token>")
def file(token):
    with LOCK:
        item = READY.pop(token, None)
    if not item:
        return "Link expired. Prepare the download again.", 404
    folder, path, name, _ = item
    resp = send_file(path, as_attachment=True, download_name=name)
    resp.call_on_close(lambda: shutil.rmtree(folder, ignore_errors=True))
    return resp


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)))
