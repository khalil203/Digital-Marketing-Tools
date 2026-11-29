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
    supabase_jwt_secret: str = ""  # Supabase: Project Settings -> API -> JWT Secret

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
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_for_startup(self) -> None:
        """Refuse unsafe configurations before the server starts."""
        if self.is_production and self.auth_mode != "supabase":
            raise RuntimeError("AUTH_MODE must be 'supabase' when ENVIRONMENT=production.")
        if self.auth_mode == "supabase" and not self.supabase_jwt_secret:
            raise RuntimeError("SUPABASE_JWT_SECRET is required when AUTH_MODE=supabase.")
        if self.is_production and self.database_url.startswith("sqlite"):
            raise RuntimeError("Use a PostgreSQL DATABASE_URL in production, not SQLite.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
