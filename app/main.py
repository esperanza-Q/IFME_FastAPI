import logging

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.request_id import RequestIdMiddleware
from app.routers import compare, decision_report, world_summary

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    get_settings()

    app = FastAPI(title="IFME AI API", version="1.0.0")
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)

    app.include_router(compare.router)
    app.include_router(decision_report.router)
    app.include_router(world_summary.router)
    return app


app = create_app()
