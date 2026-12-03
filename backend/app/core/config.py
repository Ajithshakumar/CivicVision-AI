from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_STORAGE_DIR = BASE_DIR / "storage"
DEFAULT_DB_PATH = DEFAULT_STORAGE_DIR / "civicvision.db"


class Settings(BaseSettings):
    APP_NAME: str = "CivicVision AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-civicvision-secret-key-change-in-production-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    DATABASE_URL: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    STORAGE_DIR: str = str(DEFAULT_STORAGE_DIR)
    MAX_UPLOAD_MB: int = 10

    YOLO_MODEL_PATH: str = str(BASE_DIR / "ml" / "models" / "civic_yolo.pt")
    AI_CONFIDENCE_THRESHOLD: float = 0.30
    DUPLICATE_RADIUS_METERS: float = 120.0
    DUPLICATE_LOOKBACK_DAYS: int = 30

    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    ENABLE_REVERSE_GEOCODING: bool = False
    NOMINATIM_USER_AGENT: str = "CivicVisionAI/1.0"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def storage_path(self) -> Path:
        path = Path(self.STORAGE_DIR)
        if not path.is_absolute():
            path = (BASE_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        (path / "uploads").mkdir(parents=True, exist_ok=True)
        (path / "annotated").mkdir(parents=True, exist_ok=True)
        (path / "repairs").mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
