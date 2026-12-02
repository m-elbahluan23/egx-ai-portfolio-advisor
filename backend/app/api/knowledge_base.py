"""Research knowledge base (internal): the researcher saves notes here, agents search them."""

from fastapi import APIRouter, Header, HTTPException

from app.core.config import INGEST_API_KEY
from app.schemas.api import IngestRequest, SearchRequest
from app.services import vectors

router = APIRouter()

@router.post("/ingest")
def ingest(body: IngestRequest, x_api_key: str = Header(default="")):
    if x_api_key != INGEST_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    doc_id = vectors.add_document(body.text, body.metadata)
    return {"message": "Document indexed successfully", "document_id": doc_id}


@router.post("/search")
def search(body: SearchRequest):
    return {"results": vectors.search(body.query, body.k)}
