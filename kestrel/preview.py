#!/usr/bin/env python3
"""Preview the Kestrel UI on a PC. No installs needed, only Python 3.

    python preview.py              launcher in a 1280x720 landscape window
    python preview.py --site       the catalog website instead
    python preview.py --shots      save a PNG of every screen into screenshots/
    python preview.py --size 1600x900
"""
import argparse
import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))

SHOTS = [  # (file name, page, virtual milliseconds to let it run[, window size])
    ("1-home", "app/index.html?screen=home&shot=1", 5000),
    ("2-games", "app/index.html?screen=games&shot=1", 5000),
    ("3-game", "app/index.html?screen=game&sel=0&shot=1", 5000),
    ("4-editions", "app/index.html?screen=game&sel=0&tab=editions&shot=1", 5000),
    ("5-launching", "app/index.html?screen=game&sel=0&start=1&holdjob=1&shot=1", 5000),
    ("6-root", "app/index.html?screen=root&shot=1", 5000),
    ("7-root-refused", "app/index.html?screen=denied&shot=1", 5000),
    ("8-system", "app/index.html?screen=system&shot=1", 5000),
    ("9-website", "index.html", 5000, "1280,1900"),
]


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def find_browser():
    """Edge or Chrome: both can open a chromeless app window and take headless screenshots."""
    paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for p in paths:
        if os.path.exists(p):
            return p
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    return None


def main():
    ap = argparse.ArgumentParser(description="Preview the Kestrel UI.")
    ap.add_argument("--site", action="store_true", help="open the catalog website")
    ap.add_argument("--shots", action="store_true", help="write screenshots/*.png and exit")
    ap.add_argument("--size", default="1280x720", help="window size, WIDTHxHEIGHT")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    width, height = (int(n) for n in args.size.lower().split("x"))

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", args.port), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = "http://127.0.0.1:%d/" % server.server_address[1]
    browser = find_browser()
    profile = tempfile.mkdtemp(prefix="kestrel-preview-")
    common = ["--user-data-dir=" + profile, "--no-first-run", "--no-default-browser-check"]
    window = "--window-size=%d,%d" % (width, height)
    try:
        if args.shots:
            if not browser:
                sys.exit("Screenshots need Edge or Chrome installed.")
            out = os.path.join(ROOT, "screenshots")
            os.makedirs(out, exist_ok=True)
            for name, page, ms, *tall in SHOTS:
                if not os.path.exists(os.path.join(ROOT, page.split("?")[0])):
                    continue
                png = os.path.join(out, name + ".png")
                size_arg = "--window-size=" + tall[0] if tall else window
                subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                                "--virtual-time-budget=%d" % ms, "--screenshot=" + png,
                                size_arg, *common, origin + page],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
                print("wrote" if os.path.exists(png) else "FAILED", os.path.relpath(png, ROOT))
            return
        url = origin + ("index.html" if args.site else "app/index.html")
        print("Serving", url, "- close the window (or press Ctrl+C) to stop.")
        if browser:
            subprocess.Popen([browser, "--app=" + url, window, *common]).wait()
        else:
            webbrowser.open(url)
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
