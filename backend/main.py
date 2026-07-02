from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.base import Base
from app.db.session import async_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create data directories
    Path(settings.CT_DATA_PATH).mkdir(parents=True, exist_ok=True)
    Path(settings.ANNOTATIONS_PATH).mkdir(parents=True, exist_ok=True)

    # Create all tables (use alembic in production)
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    await async_engine.dispose()


app = FastAPI(
    title="CT Annotation Platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
from app.api import auth, users, studies, series, jobs, annotations  # noqa: E402

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(studies.router, prefix="/api/studies", tags=["studies"])
app.include_router(series.router, prefix="/api/series", tags=["series"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(annotations.router, prefix="/api/annotations", tags=["annotations"])


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
