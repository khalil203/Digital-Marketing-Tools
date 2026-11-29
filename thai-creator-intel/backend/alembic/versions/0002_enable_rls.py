"""Enable Row Level Security on every table (PostgreSQL / Supabase only).

Supabase automatically exposes tables through its public REST API. Turning on RLS
with no policies means the public "anon" and "authenticated" keys can read NOTHING
directly — all access must go through our FastAPI backend, which enforces roles
and writes audit logs. (The backend connects as the database owner, which bypasses RLS.)

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = [
    "app_users", "app_settings", "categories", "creators", "social_accounts", "creator_metrics",
    "creator_contacts", "brands", "brand_social_accounts", "brand_contacts", "evidence",
    "brand_relationships", "campaigns", "campaign_creators", "outreach", "provider_sources",
    "consent_records", "audit_logs",
]


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return  # SQLite (local development) has no RLS
    for t in TABLES:
        op.execute(f'ALTER TABLE "{t}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for t in TABLES:
        op.execute(f'ALTER TABLE "{t}" DISABLE ROW LEVEL SECURITY')
