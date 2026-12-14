"""A 股监控 Web 后端入口（多用户 / 认证 / 共享行情缓存）。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import admin as admin_api
from .api import charts as charts_api
from .api import config as config_api
from .api import market as market_api
from .api import zt as zt_api
from .auth.router import router as auth_router
from .db import Database
from .paths import FRONTEND_DIST, ensure_dirs
from .scripts.bootstrap import seed_database
from .services.quote_hub import QuoteHub
from .settings import Settings

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class _CachedStaticFiles(StaticFiles):
    """静态资源缓存头：Vite 产物文件名带 hash，可长缓存；index 必须回源校验。

    旧逻辑无任何 Cache-Control，浏览器每次打开都要对每个 chunk 发
    条件请求；部署新版后又可能因启发式缓存拿到旧 index 引用已删除的
    chunk（白屏）。assets 长缓存 immutable + index no-cache 两头都解决。
    """

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        path = str(full_path).replace("\\", "/")
        if "/assets/" in path:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.endswith("index.html"):
            response.headers["Cache-Control"] = "no-cache"
        return response


def _origin_allowed(request: Request, origin: str, settings: Settings) -> bool:
    if origin in settings.cors_origins:
        return True
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if origin == expected:
        return True
    # 开发模式：Vite 5173 通过代理访问本机后端
    hostname = request.url.hostname or ""
    if hostname in ("127.0.0.1", "localhost"):
        return origin.startswith(("http://127.0.0.1:", "http://localhost:"))
    return False


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings.from_env()
    ensure_dirs()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    database = Database(settings.database_url, settings.data_dir)
    hub = QuoteHub(settings) if settings.quote_hub_enabled else None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.auto_create_schema:
            database.create_all()
        else:
            database.check_schema()
        seed_database(database, settings)
        if hub is not None:
            hub.start()
        try:
            yield
        finally:
            if hub is not None:
                hub.stop()
            database.dispose()

    app = FastAPI(title="A 股监控 Web", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = database
    app.state.quote_hub = hub

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def _origin_guard(request: Request, call_next):
        if request.method in _UNSAFE_METHODS and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin and not _origin_allowed(request, origin, settings):
                return JSONResponse(
                    status_code=403, content={"detail": "跨站请求被拒绝"}
                )
        return await call_next(request)

    app.include_router(auth_router)
    app.include_router(admin_api.router)
    app.include_router(config_api.router)
    app.include_router(market_api.router)
    app.include_router(charts_api.router)
    app.include_router(zt_api.router)

    @app.get("/api/health")
    def health():
        return {"ok": True}

    if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
        app.mount(
            "/",
            _CachedStaticFiles(directory=str(FRONTEND_DIST), html=True),
            name="frontend",
        )
    else:
        @app.get("/")
        def dev_hint():
            return {
                "message": "前端尚未构建。开发模式请运行 frontend 下的 npm run dev；"
                           "或执行 npm run build 后重启后端。",
                "api": "/docs",
            }

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=False)
