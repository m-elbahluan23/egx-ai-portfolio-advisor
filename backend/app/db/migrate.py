"""Schema changes after migrations/001_schema.sql (which PostgreSQL runs once, on an empty database)."""

from app.db.session import execute

# Schema changes after 001_schema.sql. Each statement is safe to run again,
# so the API runs them all at every start (that upgrades older databases too).
MIGRATIONS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS age INTEGER",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS retirement_age INTEGER",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS monthly_income_goal DECIMAL(12,2)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS monthly_savings DECIMAL(12,2)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS risk_level VARCHAR(10)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS language VARCHAR(2) DEFAULT 'en'",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarded BOOLEAN DEFAULT FALSE",
    # No default goals any more: these come from the start-up questions
    "ALTER TABLE users ALTER COLUMN asset_class_targets DROP DEFAULT",
    "ALTER TABLE users ALTER COLUMN region_targets DROP DEFAULT",
    # Research runs: each researcher run with its live steps (what the MCP browser agent did)
    """CREATE TABLE IF NOT EXISTS research_runs (
           id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
           topic TEXT,
           mode VARCHAR(10),
           trigger VARCHAR(10) DEFAULT 'manual',
           status VARCHAR(10) DEFAULT 'pending',
           steps JSONB DEFAULT '[]',
           result JSONB,
           error TEXT,
           created_at TIMESTAMP DEFAULT NOW(),
           finished_at TIMESTAMP
       )""",
]


def migrate() -> None:
    for sql in MIGRATIONS:
        execute(sql)
