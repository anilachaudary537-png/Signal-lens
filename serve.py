"""SignalLens local server.

Serves the static workspace and a small, read-only market-data proxy for
Yahoo Finance and Binance. The Yahoo proxy is required for forex and metals
candles because the browser cannot call Yahoo directly (no CORS headers).
Binance is proxied first as well, then the browser falls back to the public
Binance and Binance.US APIs directly.

Usage:
    python serve.py
    python serve.py 8080

No third-party packages, no API key, no account.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else int(os.environ.get("PORT", "4321"))
OPEN_BROWSER = "--open" in sys.argv[1:]

# Only the instruments the app actually offers. This prevents the proxy from
# becoming an open URL fetcher.
YAHOO_SYMBOLS = {
    # CME FX futures
    "6E=F", "6B=F", "6J=F", "6S=F", "6A=F", "6C=F", "6N=F", "6M=F",
    "6Z=F", "6L=F", "CNH=F", "RP=F", "RY=F", "RF=F",
    # COMEX / NYMEX metals futures
    "GC=F", "SI=F", "HG=F", "PL=F", "PA=F", "ALI=F",
}
YAHOO_INTERVALS = {"15m", "1h", "1d"}
YAHOO_RANGES = {"5d", "1mo", "2mo", "3mo", "6mo", "1y", "2y"}
YAHOO_HOSTS = ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")

BINANCE_SYMBOLS = {
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT",
    "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT", "LTCUSDT", "BCHUSDT",
    "TRXUSDT", "TONUSDT", "SUIUSDT", "NEARUSDT", "APTUSDT", "ARBUSDT",
    "OPUSDT", "ATOMUSDT", "FILUSDT", "INJUSDT", "SEIUSDT", "PEPEUSDT",
    "SHIBUSDT", "PAXGUSDT",
}
BINANCE_INTERVALS = {"1m", "15m", "1h", "4h", "1d"}
BINANCE_HOSTS = ("https://api.binance.com", "https://api.binance.us")
BINANCE_MAX_LIMIT = 500

CACHE_SECONDS = 30
CACHE: dict[str, tuple[float, bytes]] = {}
CACHE_LOCK = threading.Lock()

SYMBOL_RE = re.compile(r"^[A-Za-z0-9=.\-]{1,16}$")
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
}


class Handler(SimpleHTTPRequestHandler):
    server_version = "SignalLens/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        super().end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self.send_json({"ok": True, "proxy": "yahoo+binance"})
            return
        if parsed.path == "/api/live/yahoo":
            self.handle_yahoo(parsed.query)
            return
        if parsed.path == "/api/live/binance":
            self.handle_binance(parsed.query)
            return
        super().do_GET()

    def send_json(self, payload: dict, status: int = 200, cache: str = "no-store") -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def handle_yahoo(self, query: str) -> None:
        params = parse_qs(query)
        symbol = (params.get("symbol") or [""])[0].strip()
        interval = (params.get("interval") or ["1d"])[0].strip()
        span = (params.get("range") or ["6mo"])[0].strip()

        if not SYMBOL_RE.match(symbol) or symbol not in YAHOO_SYMBOLS:
            self.send_json({"error": "That market symbol is not enabled for the local data proxy."}, 400)
            return
        if interval not in YAHOO_INTERVALS or span not in YAHOO_RANGES:
            self.send_json({"error": "Unsupported interval or range."}, 400)
            return

        key = f"{symbol}|{interval}|{span}"
        now = time.time()
        with CACHE_LOCK:
            hit = CACHE.get(key)
            if hit and now - hit[0] < CACHE_SECONDS:
                self.send_cached(hit[1])
                return

        path = (
            "/v8/finance/chart/"
            + quote(symbol, safe="=.-")
            + "?interval=" + quote(interval)
            + "&range=" + quote(span)
            + "&includePrePost=false"
        )
        headers = dict(BROWSER_HEADERS)
        headers["Referer"] = "https://finance.yahoo.com/"

        last_error = "Yahoo Finance is unreachable from this machine."
        last_detail = ""
        last_status = 502
        for host in YAHOO_HOSTS:
            upstream = host + path
            try:
                with urlopen(Request(upstream, headers=headers), timeout=15) as response:
                    body = response.read()
                    if response.status != 200:
                        raise HTTPError(upstream, response.status, "upstream error", response.headers, None)
                json.loads(body)
            except HTTPError as exc:
                if exc.code == 429:
                    last_error = "Yahoo is rate limiting requests. Try again in a minute."
                elif exc.code in (401, 403):
                    last_error = "Yahoo rejected the data request. Retry in a moment."
                else:
                    last_error = f"Yahoo request failed ({exc.code})."
                last_status = 429 if exc.code == 429 else 502
                continue
            except (URLError, TimeoutError, OSError) as exc:
                last_error = "Yahoo Finance is unreachable from this machine."
                last_detail = str(exc)
                last_status = 502
                continue
            except ValueError:
                last_error = "Yahoo returned an unexpected response."
                last_status = 502
                continue

            with CACHE_LOCK:
                CACHE[key] = (time.time(), body)
            self.send_cached(body)
            return

        payload = {"error": last_error}
        if last_detail:
            payload["detail"] = last_detail
        self.send_json(payload, last_status)

    def handle_binance(self, query: str) -> None:
        params = parse_qs(query)
        symbol = (params.get("symbol") or [""])[0].strip().upper()
        interval = (params.get("interval") or ["1d"])[0].strip()
        try:
            limit = int((params.get("limit") or ["301"])[0])
        except ValueError:
            limit = 301

        if not SYMBOL_RE.match(symbol) or symbol not in BINANCE_SYMBOLS:
            self.send_json({"error": "That crypto symbol is not enabled for the local data proxy."}, 400)
            return
        if interval not in BINANCE_INTERVALS:
            self.send_json({"error": "Unsupported candle interval."}, 400)
            return
        if limit < 210 or limit > BINANCE_MAX_LIMIT:
            limit = 301

        key = f"binance|{symbol}|{interval}|{limit}"
        now = time.time()
        with CACHE_LOCK:
            hit = CACHE.get(key)
            if hit and now - hit[0] < CACHE_SECONDS:
                self.send_cached(hit[1])
                return

        path = (
            "/api/v3/klines?symbol=" + quote(symbol)
            + "&interval=" + quote(interval)
            + "&limit=" + str(limit)
        )
        last_error = "Binance is unreachable from this machine."
        for host in BINANCE_HOSTS:
            upstream = host + path
            try:
                with urlopen(Request(upstream, headers=BROWSER_HEADERS), timeout=15) as response:
                    body = response.read()
                    if response.status != 200:
                        raise HTTPError(upstream, response.status, "upstream error", response.headers, None)
                rows = json.loads(body)
                if not isinstance(rows, list) or len(rows) < 205:
                    last_error = "Binance returned too few candles."
                    continue
            except HTTPError as exc:
                if exc.code == 451:
                    last_error = "Binance is not available from this network."
                elif exc.code == 429:
                    last_error = "Binance is rate limiting requests. Try again in a minute."
                else:
                    last_error = f"Binance request failed ({exc.code})."
                continue
            except (URLError, TimeoutError, OSError):
                last_error = "Binance is unreachable from this machine."
                continue
            except ValueError:
                last_error = "Binance returned an unexpected response."
                continue

            with CACHE_LOCK:
                CACHE[key] = (time.time(), body)
            self.send_cached(body)
            return

        self.send_json({"error": last_error}, 502)

    def send_cached(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=30")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        if self.path.startswith("/api/"):
            sys.stderr.write("  proxy %s\n" % (fmt % args))
        elif not self.path.endswith((".js", ".css", ".png", ".jpg", ".webp", ".svg", ".woff2")):
            super().log_message(fmt, *args)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("")
    print("  SignalLens")
    print("  http://127.0.0.1:%d/app.html" % PORT)
    print("  Crypto: Binance public API (local proxy first) · Forex/metals: Yahoo Finance via local proxy")
    print("  Press Ctrl+C to stop.")
    print("")
    if OPEN_BROWSER:
        opener = threading.Timer(0.8, lambda: webbrowser.open("http://127.0.0.1:%d/app.html" % PORT))
        opener.daemon = True
        opener.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
