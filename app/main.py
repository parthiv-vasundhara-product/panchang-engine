"""FastAPI app factory.  Run:

    uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000

Private service: keep it off the public internet; Node.js calls it with
the X-Internal-Token header.
"""
from __future__ import annotations

import os

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo import MongoClient

from .api.routes import internal, public
from .astronomy.ephemeris import AstronomyAdapter
from .config import ENGINE_VERSION, Settings, load_settings
from .locations import seed_documents
from .persistence.repository import PanchangRepository
from .rules.registry import ProfileRegistry
from .services.panchang_service import PanchangService, ServiceError

log = logging.getLogger("panchang")


def build_service(settings: Settings, db=None, adapter=None) -> PanchangService:
    """Connect, create indexes, seed built-in cities and profiles, and return the service (also used by scripts)."""
    if db is None:
        client = MongoClient(settings.mongo_uri, tz_aware=True, serverSelectionTimeoutMS=5000)
        db = client[settings.mongo_db]
    repo = PanchangRepository(db)
    repo.ensure_indexes()
    repo.upsert_locations(seed_documents(), insert_only=True)
    registry = ProfileRegistry()
    for p in registry.all():
        repo.upsert_profile({"name": p.display_name, "status": "active", **p.snapshot()})
    adapter = adapter or AstronomyAdapter(convention=os.environ.get("PANCHANG_CONVENTION", "drik-v1"))
    return PanchangService(adapter, repo, registry, settings)


def create_app(settings: Settings | None = None, db=None, adapter=None) -> FastAPI:
    settings = settings or load_settings()
    if not settings.allow_no_auth and not settings.internal_token:
        raise RuntimeError("INTERNAL_API_TOKEN is required (or ALLOW_NO_AUTH=true for local dev)")
    service = build_service(settings, db, adapter)

    app = FastAPI(
        title="Panchang Engine", version=ENGINE_VERSION,
        description=("Self-hosted Panchang for India (Skyfield + JPL DE440s, Lahiri, Drik-style conventions).\n\n"
                     "**Main endpoint:** `GET /v1/panchang` with `city` (name/slug) or `lat`+`lon`; `date` is optional "
                     "(defaults to today).\n\nAll `/v1/*` calls need the `X-Internal-Token` header: click **Authorize**. "
                     "Beta: calculated times may differ by a few minutes from other almanacs."),
        openapi_tags=[{"name": "Panchang", "description": "Daily Panchang by city or coordinates"},
                      {"name": "Rashifal", "description": "Daily, weekly, monthly and yearly Moon-sign Gochar readings and graha transits"},
                      {"name": "Reference", "description": "Cities, profiles, self test"},
                      {"name": "Batch", "description": "Precalculate a date range for a city"},
                      {"name": "Health", "description": "Public liveness and readiness"}])
    app.state.settings = settings
    app.state.service = service
    app.include_router(public)
    app.include_router(internal)

    @app.exception_handler(ServiceError)
    async def _service_error(_: Request, e: ServiceError):
        return JSONResponse({"error": {"code": e.code, "message": e.message}}, status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e: RequestValidationError):
        msg = "; ".join(f"{'.'.join(map(str, x['loc'][1:]))}: {x['msg']}" for x in e.errors())
        return JSONResponse({"error": {"code": "INVALID_REQUEST", "message": msg}}, status_code=422)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, e: Exception):
        log.exception("unhandled error")  # details stay in logs, never in the response
        return JSONResponse({"error": {"code": "INTERNAL_ERROR", "message": "internal error"}},
                            status_code=500)

    return app
