import logging
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
logger = logging.getLogger("dentora")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

    secret_key: str = "change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    database_url: str = f"sqlite:///{BASE_DIR / 'dentora.db'}"
    upload_dir: Path = BASE_DIR / "uploads"
    max_upload_mb: int = 15
    cors_origins: list[str] = ["http://localhost:5173"]

    use_mock_ai: bool = True
    preload_models: bool = True
    ai_device: str = "auto"
    ai_models_dir: Path = BASE_DIR.parent / "ai_models"
    ai_service_url: str | None = None
    ai_service_key: str | None = None


settings = Settings()
settings.upload_dir = Path(settings.upload_dir).resolve()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
settings.ai_models_dir = Path(settings.ai_models_dir).resolve()

if settings.secret_key == "change-me":
    logger.warning("SECRET_KEY is using the default value. Set a real one in .env!")
