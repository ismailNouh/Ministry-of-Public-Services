from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ministry:ministry@localhost:5432/ministry"
    # No default on purpose: the app refuses to start without a real secret.
    secret_key: str
    access_token_minutes: int = 60
    cors_origins: str = ""  # comma separated; empty = same-origin only
    upload_dir: str = "uploads"
    max_upload_mb: int = 25
    frontend_dir: str = "../frontend"
    # First admin, created on startup only if no users exist yet.
    admin_email: str = ""
    admin_password: str = ""

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()

if len(settings.secret_key) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 characters")
