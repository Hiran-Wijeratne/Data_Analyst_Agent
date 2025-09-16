"""
Application configuration settings.
"""
import os
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""
    
    # OpenAI Configuration
    openai_api_key: str
    openai_model: str = "gpt-4"
    openai_max_tokens: int = 4000
    openai_temperature: float = 0.1
    
    # Database Configuration
    database_url: str
    redis_url: str
    
    # Application Configuration
    secret_key: str = "development-secret-key"
    debug: bool = False
    log_level: str = "INFO"
    
    # Sandbox Configuration
    sandbox_timeout: int = 30
    sandbox_memory_limit: str = "512M"
    sandbox_cpu_limit: float = 1.0
    
    # File Upload Configuration
    max_file_size: int = 50 * 1024 * 1024  # 50MB
    upload_dir: str = "/tmp/uploads"
    
    # S3 Configuration (Optional)
    s3_bucket: Optional[str] = None
    s3_access_key: Optional[str] = None
    s3_secret_key: Optional[str] = None
    
    class Config:
        env_file = ".env"


# Global settings instance
settings = Settings()