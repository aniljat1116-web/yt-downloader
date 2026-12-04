#!/bin/sh
# PO-token server (127.0.0.1:4416). If a proxy is set, mint tokens through the
# same IP that yt-dlp will use, since tokens are checked against the requester.
if [ -n "$PROXY_URL" ]; then
  HTTPS_PROXY="$PROXY_URL" HTTP_PROXY="$PROXY_URL" node /opt/bgutil/server/build/main.js &
else
  node /opt/bgutil/server/build/main.js &
fi
exec gunicorn app:app --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 900
