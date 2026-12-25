"""The dashboard is local-only and holds your application history, so:

* every request must carry a localhost Host header (blocks DNS rebinding);
* every write needs the X-Job-Buddy: 1 header, which a cross-site form or <img> cannot send, and an
  Origin, when the browser sends one, on localhost (blocks CSRF);
* request bodies are capped, and every response carries a strict CSP and no-store.
"""
from urllib.parse import urlparse

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

LOCAL_HOSTS = ("127.0.0.1", "localhost")
MAX_BODY = 100_000
CSP = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
# FastAPI's /docs page loads Swagger UI from a CDN: allow that there, and only there.
DOCS_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
            "connect-src 'self'; frame-ancestors 'none'")


def _hostname(host_header):
    host = (host_header or "").strip()
    if host.startswith("["):                      # [::1]:8766
        return host[1:host.find("]")]
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


async def guard(request: Request, call_next):
    if _hostname(request.headers.get("host")) not in LOCAL_HOSTS:
        return JSONResponse({"error": "bad host"}, status_code=403)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        try:
            if int(request.headers.get("content-length") or 0) > MAX_BODY:
                return JSONResponse({"error": "body too large"}, status_code=413)
        except ValueError:
            return JSONResponse({"error": "bad content-length"}, status_code=400)
    response = await call_next(request)
    docs = request.url.path in ("/api/docs", "/api/redoc")
    response.headers["Content-Security-Policy"] = DOCS_CSP if docs else CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/") or request.url.path in ("/", "/index.html"):
        response.headers["Cache-Control"] = "no-store"
    return response


def require_write(request: Request):
    if request.headers.get("x-job-buddy") != "1":
        raise HTTPException(403, "forbidden")
    origin = request.headers.get("origin")
    if origin and urlparse(origin).hostname not in LOCAL_HOSTS:
        raise HTTPException(403, "cross-origin")
