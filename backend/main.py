"""OpportunityMatch API: creates the FastAPI app and plugs in the routers.

Run with:  python -m uvicorn backend.main:app --reload
Interactive API docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.database import create_tables
from backend.routers import auth, collection, dashboard, opportunities, profile, saved


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(title="OpportunityMatch API", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().csv(get_settings().cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for module in (auth, profile, opportunities, saved, dashboard, collection):
    app.include_router(module.router)


@app.get("/health", tags=["operations"])
def health():
    return {"status": "ok"}
