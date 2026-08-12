from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # App
    APP_NAME: str = "TradeLink API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "your-secret-key-change-in-production"

    # Database - Use asyncpg for async operations
    DATABASE_URL: str = "postgresql+asyncpg://postgres:dj2004@127.0.0.1:5432/tradelink_fast"

    # Sync URL for Alembic migrations
    DATABASE_SYNC_URL: str = "postgresql://postgres:dj2004@127.0.0.1:5432/tradelink_fast"

    # JWT
    JWT_SECRET: str = "your-jwt-secret-change-in-production"
    JWT_PENDING_SECRET: str = "your-jwt-pending-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRES_IN: str = "7d"
    JWT_PENDING_EXPIRES_IN: int = 5

    # Encryption
    ENCRYPTION_KEY: str = "727628f070128546e2203f9b3b499764551c7b1d588b925ebc50facfe6efa304"

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    # Email
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_SECURE: bool = False
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_FROM: str = "noreply@tradelink.com"

    # Firebase Admin
    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_CLIENT_EMAIL: str | None = None
    FIREBASE_PRIVATE_KEY: str | None = None

    # MinIO / S3
    AWS_REGION: str | None = None
    S3_BUCKET: str = "tradelink-media"

    # App URL
    NEXT_PUBLIC_APP_URL: str = "http://localhost:3000"

    class Config:
        """Load environment variables from a local .env file."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()
