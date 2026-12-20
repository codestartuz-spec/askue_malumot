from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .init_db import init_db
from .services.devices import client_ip, req_ctx, req_ip
from .routers import (dynlist, botusers, register, terms, audit, auth, brigades, drill, dynamics, map as map_router, meta, posts, republic, nation, reports, system,
                      telegram, uploads, users, devices, ag, agq, appsettings, daily, loss, akt, districts, operators, generator, zayavka, rdash, cdash, positions)


def _safe_p5() -> None:
    try:
        republic.upgrade_p5()
    except Exception:  # noqa: BLE001
        pass
    try:
        nation.upgrade_p5()
    except Exception:  # noqa: BLE001
        pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    try:
        republic.upgrade_stored()
    except Exception:  # noqa: BLE001
        pass
    import threading                       # eski PDF'lardan 5-bet (8-jadval) — fonda, ishga tushishni kechiktirmaydi
    threading.Thread(target=_safe_p5, daemon=True).start()
    yield


app = FastAPI(title="ASKUE ma'lumot", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=800)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                   allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def _ip_ctx(request, call_next):
    req_ip.set(client_ip(request))
    ctx: dict = {}
    req_ctx.set(ctx)
    resp = await call_next(request)
    # Fayl yuklab olish / ochish (Excel, PDF, rasm, asl PDF, faktura, zaxira...) — harakatlar jurnaliga «yuklash»
    if (resp.status_code == 200 and ctx.get("user") and request.url.path.startswith("/api/")
            and "content-disposition" in resp.headers):
        from starlette.concurrency import run_in_threadpool
        from .routers.audit import log_download
        try:
            await run_in_threadpool(log_download, ctx, req_ip.get(), request.url.path, str(request.url.query),
                                    resp.headers.get("content-disposition", ""))
        except Exception:  # noqa: BLE001 — jurnal xatosi yuklab olishni to'xtatmasin
            pass
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    # same-origin bo'lsa OSM plitkalari Referer'siz so'raladi va 403 «Access blocked» qaytaradi; origin yetarli.
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
    if request.headers.get("x-forwarded-proto") == "https":
        resp.headers.setdefault("Strict-Transport-Security", "max-age=15552000")
    if request.url.path.startswith("/api/") and "cache-control" not in resp.headers:
        resp.headers["Cache-Control"] = "no-store"
    return resp


for r in (auth, users, meta, register, terms, botusers, dynamics, drill, brigades, uploads, audit, map_router, telegram, reports, republic, nation, ag, agq, system, posts, devices, appsettings, daily, loss, akt, districts, operators, generator, zayavka, rdash, cdash, positions, dynlist):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True}


dist = settings.frontend_dist
if (dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Topilmadi"}, status_code=404)
        f = (dist / path).resolve()
        if path and f.is_file() and dist in f.parents:
            if path == "sw.js":             # service worker: har safar tekshirilsin (yangilanish darhol yetib borsin)
                return FileResponse(f, media_type="text/javascript", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})
            if path == "manifest.webmanifest":
                return FileResponse(f, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})
            return FileResponse(f)
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
