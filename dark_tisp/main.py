"""DARK-TISP FastAPI application entry point."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import __version__
from .api import (
    routes_admin,
    routes_analysis,
    routes_auth,
    routes_iocs,
    routes_sharing,
)
from .config import settings
from .database import init_db
from .standards.taxii import router as taxii_router

_HERE = Path(__file__).parent
templates = Jinja2Templates(directory=str(_HERE / "templates"))

app = FastAPI(
    title="DARK-TISP",
    description="Secure, modular Threat Intelligence Sharing Platform",
    version=__version__,
)

app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")

# REST API
app.include_router(routes_auth.router)
app.include_router(routes_iocs.router)
app.include_router(routes_analysis.router)
app.include_router(routes_sharing.router)
app.include_router(routes_admin.router)
# Standards-based distribution
app.include_router(taxii_router)


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/healthz", tags=["system"])
def healthz():
    return {"status": "ok", "service": "dark-tisp", "version": __version__,
            "org": settings.org_name}


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/ui")


@app.get("/ui", response_class=HTMLResponse, include_in_schema=False)
def ui(request: Request):
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "org": settings.org_name, "version": __version__},
    )
