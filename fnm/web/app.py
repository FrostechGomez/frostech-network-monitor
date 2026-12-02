"""FastAPI application factory for fnm-web."""

from __future__ import annotations

import logging
import os
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..backups import BackupWatch
from ..config import Config, load_config
from ..db import add_event, connect, init_db
from ..ha.bridge import HomeAssistant
from ..notify.dispatcher import Notifier
from ..router.poller import RouterPoller
from ..secrets_store import SecretStore
from . import api

log = logging.getLogger("fnm.web")
STATIC_DIR = Path(__file__).parent / "static"

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


class Ctx:
    """Per-application shared state."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._local = threading.local()
        self.secrets = SecretStore(cfg.secrets_path)
        self.notifier = Notifier(self.conn, self.secrets, simulation=cfg.simulation)
        self.ha = HomeAssistant(self.conn, self.secrets, simulation=cfg.simulation)
        self.router = RouterPoller(self.conn, self.secrets, simulation=cfg.simulation)
        self.backups = BackupWatch(self.conn, cfg.backup_dir, cfg.backup_pull_file)

    def conn(self):
        c = getattr(self._local, "conn", None)
        if c is None:
            c = connect(self.cfg.db_path)
            self._local.conn = c
        return c


def ensure_setup_code(ctx: Ctx) -> None:
    conn = ctx.conn()
    has_users = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None
    path = ctx.cfg.setup_code_path
    if has_users:
        if path.exists():
            path.unlink(missing_ok=True)
        return
    if not path.exists():
        path.write_text(secrets.token_hex(4).upper() + "\n")
        path.chmod(0o600)
    log.warning("Initial setup pending. Show the one-time setup code with: sudo fnmctl setup-code")


def create_app(cfg: Config | None = None, *, start_background: bool = True) -> FastAPI:
    cfg = cfg or load_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(cfg)
    init_db(ctx.conn())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ensure_setup_code(ctx)
        add_event(ctx.conn(), "service_started", actor="system",
                  data={"component": "web", "version": __version__}, notified=2)
        if start_background:
            ctx.notifier.start()
            ctx.ha.start()
            ctx.router.start()
            ctx.backups.start()
        yield
        ctx.notifier.stop()
        ctx.ha.stop()
        ctx.router.stop()
        ctx.backups.stop()
        add_event(ctx.conn(), "service_stopped", actor="system",
                  data={"component": "web"}, notified=2)

    app = FastAPI(title="Frostech Network Monitor", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.ctx = ctx

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        h = response.headers
        h["Content-Security-Policy"] = CSP
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            h["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "internal_error"}, status_code=500)

    app.include_router(api.router, prefix="/api")

    assets = STATIC_DIR / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "not_found"}, status_code=404)
        candidate = (STATIC_DIR / path).resolve()
        if path and candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        index = STATIC_DIR / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return HTMLResponse("<h1>FNM</h1><p>Frontend not built. Run <code>make frontend</code>.</p>")

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level="INFO", format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    os.umask(0o007)  # DB files must stay group-writable for both services
    uvicorn.run(create_app(cfg), host=cfg.host, port=cfg.port, proxy_headers=False,
                server_header=False, access_log=False, workers=1)


if __name__ == "__main__":
    main()
