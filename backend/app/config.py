import os


class Settings:
    environment = os.getenv("ENVIRONMENT", "development")  # "production" active les contrôles de sécurité
    database_url = os.getenv("DATABASE_URL", "sqlite:///./restovision.db")
    secret_key = os.getenv("SECRET_KEY", "change-me-in-production")
    token_minutes = int(os.getenv("TOKEN_MINUTES", "720"))
    anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    public_url = os.getenv("PUBLIC_URL", "http://localhost:8000")
    late_minutes = int(os.getenv("LATE_MINUTES", "10"))
    auto_create_tables = os.getenv("AUTO_CREATE_TABLES", "1") == "1"  # 0 en production (Alembic)
    utc_offset_minutes = int(os.getenv("UTC_OFFSET_MINUTES", "60"))  # Tunisie : UTC+1
    points_per_dt = int(os.getenv("POINTS_PER_DT", "1"))
    point_value_millimes = int(os.getenv("POINT_VALUE_MILLIMES", "50"))  # 100 points = 5 DT
    vision_clear_seconds = int(os.getenv("VISION_CLEAR_SECONDS", "120"))


settings = Settings()
