"""Application configuration via environment variables.

Uses pydantic-settings for type-safe configuration with validation.
Note: Several components bypass these settings in favor of hardcoded values.
"""

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Redis
    redis_url: str = Field(default="redis://localhost:6379", description="Redis connection URL")

    # OpenAI
    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI API base URL",
    )
    openai_model: str = Field(default="gpt-4o-mini", description="Model to use for summarization")
    openai_max_tokens: int = Field(default=1024, description="Maximum tokens for completion")
    openai_temperature: float = Field(default=0.3, description="Sampling temperature")

    # Retry policy
    max_retries: int = Field(default=3, description="Maximum retry attempts for failed operations")
    retry_base_delay: float = Field(
        default=1.0,
        description="Base delay in seconds for exponential backoff",
    )

    # Storage
    summary_ttl_seconds: int = Field(
        default=86400 * 30,
        description="TTL for stored summaries (default: 30 days)",
    )
    processing_lock_ttl_seconds: int = Field(
        default=300,
        description="TTL for processing lock (default: 5 minutes)",
    )

    model_config = {"env_prefix": "SUMMARIZER_", "env_file": ".env"}


def get_settings() -> Settings:
    """Create and return application settings."""
    return Settings()
