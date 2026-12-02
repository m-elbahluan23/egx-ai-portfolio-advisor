"""FastAPI entry point for the website.

Creates the app and mounts the routers in app/api/. No login: every request belongs to LOCAL_USER_ID.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import accounts, jobs, knowledge_base, research, users
from app.core.config import CORS_ORIGINS
from app.db.migrate import migrate
from app.services import vectors

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    migrate()  # add any new columns to an existing database
    yield


app = FastAPI(title="EGX AI Portfolio Advisor API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "healthy", "research_docs": vectors.count()}


for module in (users, accounts, jobs, knowledge_base, research):
    app.include_router(module.router)
