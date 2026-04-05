"""
Application configuration using Pydantic BaseSettings.
TODO(ai): Implement Settings(BaseSettings) with DB URI, Redis URI, S3 endpoint, JWT secret, LLM provider keys (Phase 0).
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """
    # App
    app_name: str = "invoice-agent"
    debug: bool = False
    
    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5433/invoice_agent"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # S3/MinIO
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minio"
    s3_secret_key: str = "minio123"
    s3_bucket: str = "invoices"
    
    # Auth/JWT
    jwt_secret: str = "CHANGE_ME_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60 * 24  # 24 hours
    
    # LLM
    openai_api_key: Optional[str] = None
    llm_model: str = "gpt-4-turbo"  # Using GPT-4-turbo for best performance
    llm_temperature: float = 0.0
    
    # OCR
    tesseract_lang: str = "eng"
    ocr_confidence_threshold: float = 0.7
    
    # Queue/Locks
    lock_ttl_seconds: int = 900  # 15 minutes
    heartbeat_interval_seconds: int = 30
    
    # CORS
    allowed_origins: list = ["http://localhost:5173", "http://localhost:3000"]

    # Feature flags
    enable_ensemble: bool = False
    enable_judge: bool = False
    enable_notifications: bool = True
    
    # Thresholds
    senior_approval_threshold: float = 10000.0  # Amount requiring senior approval
    
    # Gmail IMAP Settings
    gmail_email: Optional[str] = None
    gmail_app_password: Optional[str] = None
    gmail_imap_host: str = "imap.gmail.com"
    gmail_imap_port: int = 993
    gmail_processed_label: str = "Processed-Invoices"
    
    # Outlook IMAP Settings (prepared for future)
    outlook_email: Optional[str] = None
    outlook_app_password: Optional[str] = None
    outlook_imap_host: str = "outlook.office365.com"
    outlook_imap_port: int = 993
    outlook_processed_folder: str = "Processed"
    
    # Email Polling Settings
    email_poll_interval_seconds: int = 60  # Check every minute
    email_subject_filter: str = "invoice"  # Filter keyword (case-insensitive)
    email_enabled_providers: str = "gmail"  # Comma-separated: "gmail,outlook"
    email_polling_enabled: bool = True
    email_max_fetch_per_cycle: int = 50  # Max emails to fetch per poll cycle
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Allow extra env vars like LangChain configs to be ignored


# TODO(ai): Create singleton instance
settings = Settings()
