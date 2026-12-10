#!/usr/bin/env python3
"""Cloud build of the Health Pulse page (runs in GitHub Actions).

Reads the private sheet feed, builds the dashboard HTML with build_health.py, and writes it
AES-256-GCM encrypted to out/health.enc. Only someone with the page key (kept in the
private link, never in this repo) can read it. Secrets come from the PULSE_SECRETS
environment variable: {"url": "<feed /exec url>", "token": "<feed token>", "key": "<64 hex>"}.
"""
import base64
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_health  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402


def main():
    sec = json.loads(os.environ["PULSE_SECRETS"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    now = dt.datetime.now().isoformat(timespec="seconds")
    old = {}
    try:  # the last good copy, if the previous run saved one
        with open(build_health.FEED) as f:
            old = json.load(f)
    except (OSError, ValueError):
        pass
    try:
        url = sec["url"] + "?" + urllib.parse.urlencode({"token": sec["token"]})
        req = urllib.request.Request(url, headers={"User-Agent": "health-pulse"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("error"):
            raise RuntimeError("web app said: %s" % data["error"])
        if not data.get("daily"):
            raise RuntimeError("web app returned no Daily rows")
        data["_fetched_at"] = now
    except Exception as e:  # never echo the token
        if not old:
            print("feed failed:", type(e).__name__)
            sys.exit(1)
        data = dict(old)
        data["_error"] = "%s (at %s)" % (type(e).__name__, now)
    with open(build_health.FEED, "w") as f:
        json.dump(data, f)
    html = build_health.build_html()
    key = bytes.fromhex(sec["key"])
    iv = os.urandom(12)
    blob = iv + AESGCM(key).encrypt(iv, html.encode("utf-8"), None)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "health.enc"), "w") as f:
        f.write(base64.b64encode(blob).decode("ascii"))
    print("ok: page %d bytes, feed %s" % (len(html), "OLD COPY" if data.get("_error") else "fresh"))


if __name__ == "__main__":
    main()
