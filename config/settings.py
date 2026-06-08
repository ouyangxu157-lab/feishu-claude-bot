"""
Configuration module for Feishu Claude Bot
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Feishu Configuration
    feishu_app_id: str
    feishu_app_secret: str
    feishu_encrypt_key: Optional[str] = None
    feishu_verification_token: str

    # Anthropic Claude Configuration
    anthropic_api_key: str
    claude_model: str = "claude-sonnet-4-6"
    max_tokens: int = 4000
    temperature: float = 0.7

    # Redis Configuration
    redis_enabled: bool = True
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    redis_session_ttl: int = 3600  # 1 hour in seconds

    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    # Bot Configuration
    bot_name: str = "Claude助手"
    system_prompt: Optional[str] = None
    max_message_length: int = 2000
    daily_max_calls_per_user: int = 100

    class Config:
        env_file = ".env"
        case_sensitive = False


def get_settings() -> Settings:
    """Get application settings"""
    return Settings()


# Global settings instance
settings = get_settings()
