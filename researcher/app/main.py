"""Researcher service entry point. The routes are in api/research.py."""

import logging

from fastapi import FastAPI

from app.api import research

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="EGX AI Portfolio Advisor Researcher")
app.include_router(research.router)
