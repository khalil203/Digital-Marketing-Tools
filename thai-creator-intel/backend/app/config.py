"""Application settings.

All secrets and environment-specific values come from environment variables
(or a local `.env` file that is NEVER committed to Git). See `.env.example`.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # "development" or "production"
    environment: str = "development"

    # Local default is a SQLite file so you can start without any cloud account.
    # In Phase 2 this becomes your Supabase Postgres connection string.
    database_url: str = "sqlite:///./dev.db"

    # "dev"      -> every request acts as a local Super Admin (refused in production)
    # "supabase" -> requests must carry a valid Supabase Auth JWT
    auth_mode: str = "dev"
    supabase_url: str = ""
    # New Supabase projects sign tokens with public keys (verified via SUPABASE_URL/auth/v1/.well-known/jwks.json).
    # Older projects use a shared secret: Project Settings -> API -> JWT Secret. Either is enough.
    supabase_jwt_secret: str = ""
    # Publishable (public) key — lets the API sign people in by username on their behalf.
    supabase_anon_key: str = ""
    # Usernames that may be typed instead of an email: "linko=me@gmail.com,ann=ann@x.com"
    login_usernames: str = ""
    # The first person to sign in with this email becomes Super Admin (only while no Super Admin exists).
    bootstrap_admin_email: str = ""

    # Requests allowed per IP address per minute (0 = off). Protects against abuse and scraping.
    rate_limit_per_minute: int = 240

    # OpenAI (Phase 5). The model name is configurable so it can follow OpenAI's current models.
    openai_model: str = "gpt-6-luna"
    # YouTube Data API v3 key (Phase 3) — Google Cloud Console, free daily quota.
    youtube_api_key: str = ""
    # Meta / Instagram Graph API (Phase 3) — token of YOUR OWN Instagram professional account.
    meta_ig_user_id: str = ""
    meta_access_token: str = ""
    meta_graph_version: str = "v21.0"
    # Public research robot identity (Phase 4)
    research_user_agent: str = "ThaiCreatorIntelBot/1.0 (+contact: admin)"

    # Public address of the dashboard (used in links, e.g. submission evidence).
    public_app_url: str = "http://localhost:3000"
    # Secret for the scheduled job endpoint (Render cron). Long random string.
    cron_secret: str = ""
    # Turn on plan limits (Phase 7 billing architecture). Off = unlimited.
    billing_enforced: bool = False
    # Days after which unverified / needs-review relationships expire (PDPA data minimisation).
    retention_unverified_days: int = 365

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:3000"

    # Optional. Only needed from Phase 5 (AI features). Never hardcode it.
    openai_api_key: str = ""

    # Load clearly-labeled MOCK data on first start (development only).
    seed_mock_data: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def username_map(self) -> dict[str, str]:
        out = {}
        for pair in self.login_usernames.split(","):
            if "=" in pair:
                u, e = pair.split("=", 1)
                out[u.strip().lower()] = e.strip().lower()
        return out

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_for_startup(self) -> None:
        """Refuse unsafe configurations before the server starts."""
        if self.is_production and self.auth_mode != "supabase":
            raise RuntimeError("AUTH_MODE must be 'supabase' when ENVIRONMENT=production.")
        if self.auth_mode == "supabase" and not (self.supabase_jwt_secret or self.supabase_url):
            raise RuntimeError("AUTH_MODE=supabase needs SUPABASE_URL (recommended) or SUPABASE_JWT_SECRET.")
        if self.is_production and self.database_url.startswith("sqlite"):
            raise RuntimeError("Use a PostgreSQL DATABASE_URL in production, not SQLite.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
