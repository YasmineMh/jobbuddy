"""`jobbuddy serve`: the API and the dashboard under uvicorn, on 127.0.0.1 only."""
import importlib.util
import sys
import threading
import webbrowser

from . import db

HOST, PORT = "127.0.0.1", 8766
NEEDS_WEB = 'The dashboard needs FastAPI. From the project folder:  .venv/bin/pip install -e ".[web]"'


def serve(port=PORT, open_browser=False):
    if not all(importlib.util.find_spec(m) for m in ("fastapi", "uvicorn")):
        print(NEEDS_WEB, file=sys.stderr)
        return 1
    import uvicorn

    from .api import WEB_DIR, create_app

    db.connect().close()            # create or migrate before the first request
    url = f"http://{HOST}:{port}"
    print(f"Job Buddy: {url}   (Ctrl-C to stop)", flush=True)
    if not (WEB_DIR / "index.html").is_file():
        print("  the dashboard isn't built yet: cd frontend && npm install && npm run build")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(), host=HOST, port=port, log_level="warning", server_header=False)
    return 0
