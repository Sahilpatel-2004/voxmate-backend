
from __future__ import annotations

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import get_settings
from routes import assistant, health, messages, telephony

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="VoxMate Automatic Call Assistant Backend",
        version="2.0.0",
        description=(
            "Stateless cloud telephony webhook and authenticated "
            "recording retrieval gateway for VoxMate Flutter SQFlite app."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Root endpoint
    @app.get("/")
    def home():
        return {
            "app": "VoxMate",
            "version": "2.0.0",
            "status": "running",
            "message": "Python backend is working",
            "database": "Flutter Local SQFlite",
            "documentation": "/docs"
        }

    # API routers
    app.include_router(health.router)
    app.include_router(telephony.router)
    app.include_router(messages.router)
    app.include_router(assistant.router)

    return app


app = create_app()
