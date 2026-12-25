"""A small, polite HTTP client. GET only, https only, with retries, a size cap and a delay per host."""
import gzip
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from . import __version__

UA = f"Mozilla/5.0 (compatible; jobbuddy/{__version__})"
MAX_BYTES = 30_000_000
RETRY = {429, 500, 502, 503, 504}


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise urllib.error.HTTPError(newurl, 400, "redirect to a non-https address", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    """delays: {host suffix: seconds between two requests to it}."""

    def __init__(self, delays=None, sleep=time.sleep):
        self.delays = delays if delays is not None else {"linkedin.com": 1.2, "": 0.15}
        self.sleep = sleep
        self._opener = urllib.request.build_opener(_HttpsOnly)
        self._lock, self._next = threading.Lock(), {}

    def _wait(self, host):
        delay = next((d for suffix, d in self.delays.items() if suffix and host.endswith(suffix)),
                     self.delays.get("", 0))
        with self._lock:
            now = time.monotonic()
            at = max(now, self._next.get(host, 0))
            self._next[host] = at + delay
        if at > now:
            self.sleep(at - now)

    def get(self, url, timeout=25, retries=2):
        """Returns (status, text). Status 0 means no answer; never raises for network trouble."""
        if not url.startswith("https://"):
            return 0, ""
        host = urllib.parse.urlsplit(url).hostname or ""
        status = 0
        for attempt in range(retries + 1):
            self._wait(host)
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": UA, "Accept": "application/json,text/html;q=0.9,*/*;q=0.5",
                    "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip"})
                with self._opener.open(req, timeout=timeout) as r:
                    raw = r.read(MAX_BYTES + 1)
                    if len(raw) > MAX_BYTES:
                        return 0, ""
                    if r.headers.get("Content-Encoding") == "gzip":
                        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
                        raw = d.decompress(raw, MAX_BYTES)      # bounded: no decompression bombs
                    return r.status, raw.decode(r.headers.get_content_charset() or "utf-8", "replace")
            except urllib.error.HTTPError as e:
                status = e.code
                if e.code not in RETRY:
                    return status, ""
            except (OSError, ValueError, zlib.error, gzip.BadGzipFile, LookupError):
                status = 0
            except Exception:            # http.client errors (bad status line, incomplete read)
                status = 0
            if attempt < retries:
                self.sleep(3 * (attempt + 1))
        return status, ""

    def json(self, url, **kw):
        """Parsed JSON, or None."""
        status, body = self.get(url, **kw)
        if status != 200:
            return None
        try:
            return json.loads(body)
        except ValueError:
            return None
