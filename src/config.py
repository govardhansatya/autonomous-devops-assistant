from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from functools import lru_cache
from pathlib import Path
import os

class Settings(BaseSettings):
    """Central application settings loaded from environment / .env.

    Accepts legacy env variable names (jwt_secret_key, jwt_algorithm, etc.) via aliases.
    Unknown extras are ignored to keep startup resilient when new vars are added.
    """

    # Core
    APP_NAME: str = "Autonomous DevOps Assistant"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = Field(default=False, alias="debug")

    # LLM config
    USE_FAKE_LLM: bool = Field(default=True, description="Use mock LLM to avoid external calls")
    GOOGLE_API_KEY: str = Field(default="")
    GOOGLE_MODEL: str = Field(default="gemini-1.5-pro")
    GROQ_API_KEY: str = Field(default="")
    GROQ_MODEL: str = Field(default="llama3-70b-8192")

    # Auth/JWT (aliases for legacy .env names)
    SECRET_KEY: str = Field(default="change-this-in-prod", alias="jwt_secret_key")
    ALGORITHM: str = Field(default="HS256", alias="jwt_algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)

    # Paths / storage (aliases to support legacy names)
    BASE_DIR: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1])
    DATA_DIR: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "mock_data")
    MOCK_REPO_PATH: Path | None = Field(default=None, alias="mock_repo_path")
    LOGS_PATH: Path | None = Field(default=None, alias="logs_path")
    METRICS_DB_PATH: Path | None = Field(default=None, alias="metrics_db_path")

    # Pydantic settings config
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",  # ignore unknown env vars
    )

    def resolve_paths(self) -> None:
        """Populate optional path fields from DATA_DIR if not provided."""
        if self.MOCK_REPO_PATH is None:
            self.MOCK_REPO_PATH = self.DATA_DIR / "mock_repo"
        if self.LOGS_PATH is None:
            self.LOGS_PATH = self.DATA_DIR / "logs"
        if self.METRICS_DB_PATH is None:
            self.METRICS_DB_PATH = self.DATA_DIR / "metrics.db"

@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.resolve_paths()
    return s

settings = get_settings()
