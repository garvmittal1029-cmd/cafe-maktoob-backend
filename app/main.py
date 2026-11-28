from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers.public import router as public_router
from app.seed import seed_database


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        Base.metadata.create_all(bind=engine)
        if settings.SEED_ON_STARTUP:
            with SessionLocal() as db:
                seed_database(db)
        yield

    application = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Backend API for the Brew & Bloom (Cafe Maktoob) web application.",
        lifespan=lifespan,
    )

    allow_origins = settings.cors_origins_list
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(public_router, prefix="/api")

    @application.get("/", tags=["health"])
    def root() -> dict[str, str]:
        return {"status": "ok", "service": settings.APP_NAME}

    @application.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()

