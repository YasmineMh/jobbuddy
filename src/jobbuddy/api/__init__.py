"""FastAPI back end for the dashboard.

    api/schemas.py   typed request/response models (the front end's types come from these)
    api/routes.py    the /api routes; logic stays in analytics / settings / judge
    api/security.py  localhost-only, write protection, headers
    api/tasks.py     long jobs (run / enrich / recheck / judge / refilter) as a subprocess

The React front end (frontend/) is built into src/jobbuddy/web and served from here, so one process on
127.0.0.1 serves both. `npm run dev` in frontend/ proxies /api to this server while developing.
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .. import __version__
from . import routes, security

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

NOT_BUILT = """<!doctype html><meta charset="utf-8"><title>Job Buddy</title>
<body style="font:16px system-ui;max-width:40rem;margin:4rem auto;line-height:1.5">
<h1>The dashboard isn't built yet</h1>
<p>The API is running (<a href="/api/docs">/api/docs</a>). Build the front end once:</p>
<pre style="background:#f3f3f3;padding:1rem">cd frontend
npm install
npm run build</pre>
<p>then reload this page. While working on the front end, <code>npm run dev</code> serves it with live reload.</p>"""


def _message(detail):
    if isinstance(detail, list):   # pydantic validation errors
        parts = []
        for e in detail:
            loc = ".".join(str(x) for x in e.get("loc", ()) if x not in ("body", "query", "path"))
            parts.append(f"{loc}: {e.get('msg')}" if loc else e.get("msg", "invalid"))
        return "; ".join(parts)
    return str(detail)


def create_app(dist=WEB_DIR):
    app = FastAPI(title="Job Buddy", version=__version__, docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json",
                  description="Local API for the Job Buddy dashboard. Bound to 127.0.0.1.",
                  # Nothing leaves this machine: no tracing/metrics/log hooks, and never pick up
                  # an OTLP exporter from the environment (FASTAPI_OTEL_AUTO_CONFIGURE).
                  telemetry={"tracing": False, "metrics": False, "logs": False, "operation_spans": False,
                             "auto_configure": False})
    app.middleware("http")(security.guard)

    # One error shape for the UI: {"error": "..."}; validation failures are a plain 400.
    @app.exception_handler(HTTPException)
    async def http_error(_req, exc):
        return JSONResponse({"error": _message(exc.detail)}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_req, exc):
        return JSONResponse({"error": _message(exc.errors())}, status_code=400)

    app.include_router(routes.read)
    app.include_router(routes.write)

    real_dist = os.path.realpath(dist)

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str, request: Request):
        if path.startswith("api/"):
            raise HTTPException(404, "not found")
        index = os.path.join(real_dist, "index.html")
        if not os.path.isfile(index):
            return HTMLResponse(NOT_BUILT, status_code=200)
        if path:
            full = os.path.realpath(os.path.join(real_dist, path))
            if full.startswith(real_dist + os.sep) and os.path.isfile(full):
                headers = {"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {}
                return FileResponse(full, headers=headers)
            if "." in os.path.basename(path):          # a missing file, not an app route
                raise HTTPException(404, "not found")
        return FileResponse(index)                     # client-side route: /jobs/123, /settings/ai ...

    return app
