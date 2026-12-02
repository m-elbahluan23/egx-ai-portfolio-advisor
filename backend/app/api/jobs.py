"""Analysis jobs: queue one for the worker, read its status and results."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import current_user
from app.db import repo
from app.schemas.api import AnalyzeRequest

log = logging.getLogger(__name__)

router = APIRouter()

@router.post("/api/analyze")
def analyze(body: AnalyzeRequest, user_id: str = Depends(current_user)):
    from app.worker import run_analysis  # imported here so the API starts even if Valkey is slow

    if not repo.get_or_create_user(user_id).get("onboarded"):
        raise HTTPException(status_code=400, detail="Answer the start-up questions first")
    if not repo.user_symbols(user_id):
        raise HTTPException(status_code=400, detail="Add at least one stock to an account first")
    job = repo.create_job(user_id, "portfolio_analysis", body.model_dump())
    run_analysis.delay(job["id"])  # put the job on the queue, answer right away
    log.info("Queued analysis job %s", job["id"])
    return {"job_id": job["id"], "message": "Analysis started"}


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str, user_id: str = Depends(current_user)):
    job = repo.get_job(job_id)
    if not job or job["user_id"] != user_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/api/jobs")
def get_jobs(user_id: str = Depends(current_user)):
    return {"jobs": repo.list_jobs(user_id)}
