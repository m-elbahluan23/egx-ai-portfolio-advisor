"""Every HTTP route (path + methods), so moving routes between routers cannot lose or change one."""

from app.main import app

EXPECTED = [
    ('/api/accounts', ['GET']),
    ('/api/accounts', ['POST']),
    ('/api/accounts/{account_id}', ['DELETE']),
    ('/api/accounts/{account_id}', ['PUT']),
    ('/api/accounts/{account_id}/positions', ['GET']),
    ('/api/analyze', ['POST']),
    ('/api/instruments', ['GET']),
    ('/api/jobs', ['GET']),
    ('/api/jobs/{job_id}', ['GET']),
    ('/api/onboarding', ['POST']),
    ('/api/positions', ['POST']),
    ('/api/positions/{position_id}', ['DELETE']),
    ('/api/positions/{position_id}', ['PUT']),
    ('/api/research', ['POST']),
    ('/api/research-docs', ['GET']),
    ('/api/research-runs', ['GET']),
    ('/api/research-runs/{run_id}', ['GET']),
    ('/api/user', ['GET']),
    ('/api/user', ['PUT']),
    ('/docs', ['GET', 'HEAD']),
    ('/docs/oauth2-redirect', ['GET', 'HEAD']),
    ('/health', ['GET']),
    ('/ingest', ['POST']),
    ('/internal/research-runs/{run_id}/finish', ['POST']),
    ('/internal/research-runs/{run_id}/steps', ['POST']),
    ('/openapi.json', ['GET', 'HEAD']),
    ('/redoc', ['GET', 'HEAD']),
    ('/search', ['POST']),
]


def flat(routes):
    """FastAPI keeps each included router as one entry; list the routes inside it instead."""
    for r in routes:
        inner = getattr(r, "original_router", None)
        if inner is not None:
            yield from flat(inner.routes)
        else:
            yield r


def test_routes_unchanged():
    assert sorted((r.path, sorted(r.methods or [])) for r in flat(app.routes)) == [(p, m) for p, m in EXPECTED]
