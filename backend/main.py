"""StudentHub API: creates the FastAPI app and plugs in the routers.

Modules: Opportunities (profile, recommendations, saved, applications), ExamSprint (courses, study planner),
and Calendar & to-do (tasks, the combined calendar). The dashboard is the Home page.

Run with:  python -m uvicorn backend.main:app --reload
Interactive API docs: http://localhost:8000/docs

If the website has been built (frontend/out/, from `npm run build` in frontend/), the API also serves it,
so one server runs the whole app. That is how it runs on Render (see Dockerfile).
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import create_tables, engine
from backend.routers import (applications, auth, calendar, collection, courses, dashboard, opportunities, planner, profile,
                             saved, tasks)


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(title="StudentHub API", version="3.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().csv(get_settings().cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for module in (auth, profile, opportunities, saved, applications, dashboard, courses, planner, tasks, calendar, collection):
    app.include_router(module.router)


@app.get("/health", tags=["operations"])
def health():
    """503 when the database cannot be reached, so Render's health check catches a wrong DATABASE_URL."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "error", "database": "unreachable"}, status_code=503)
    return {"status": "ok", "database": "ok"}


# Registered last, so /api/..., /health and /docs take precedence over the website's files.
WEBSITE = Path(__file__).resolve().parent.parent / "frontend" / "out"
if WEBSITE.is_dir():
    app.mount("/", StaticFiles(directory=WEBSITE, html=True), name="website")
