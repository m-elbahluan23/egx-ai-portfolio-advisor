"""Research knowledge base in PostgreSQL + pgvector."""

from app.db.session import query, query_one
from app.services.embeddings import embed


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7f}" for v in values) + "]"


def add_document(text: str, metadata: dict | None = None) -> str:
    row = query_one(
        """INSERT INTO research_docs (text, metadata, embedding)
           VALUES (%(t)s, %(m)s, %(e)s::vector) RETURNING id""",
        {"t": text, "m": metadata or {}, "e": _vector_literal(embed(text))},
    )
    return row["id"]


def search(text: str, k: int = 5) -> list[dict]:
    """Closest documents first. score = cosine similarity (1 is identical)."""
    rows = query(
        """SELECT id, text, metadata, created_at,
                  1 - (embedding <=> %(e)s::vector) AS score
           FROM research_docs
           ORDER BY embedding <=> %(e)s::vector
           LIMIT %(k)s""",
        {"e": _vector_literal(embed(text)), "k": k},
    )
    return rows


def count() -> int:
    return query_one("SELECT COUNT(*) AS n FROM research_docs")["n"]
