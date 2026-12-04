#!/bin/sh
# PO-token server (listens on 127.0.0.1:4416; the yt-dlp plugin finds it automatically)
node /opt/bgutil/server/build/main.js &
exec gunicorn app:app --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 900
