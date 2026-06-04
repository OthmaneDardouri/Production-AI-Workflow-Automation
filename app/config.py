import os
import logging
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application configuration from environment variables."""

    # API Settings
    API_TITLE: str = "Production AI Workflow Automation"
    API_VERSION: str = "1.0.0"
    LOG_LEVEL: str = "INFO"
    DEBUG: bool = False

    # LLM Configuration
    OPENAI_API_KEY: str = ""
    MODEL: str = "gpt-4-turbo-preview"
    MAX_TOKENS: int = 2000
    TEMPERATURE: float = 0.7

    # Retry Configuration
    MAX_RETRIES: int = 3
    RETRY_DELAY_MS: int = 1000
    RETRY_BACKOFF_FACTOR: float = 2.0

    # Monitoring
    ENABLE_TRACING: bool = True
    TRACE_SAMPLE_RATE: float = 1.0
    ENABLE_METRICS: bool = True

    # Database (optional for state persistence)
    DATABASE_URL: str = "sqlite:///./workflow.db"

    # Server
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
