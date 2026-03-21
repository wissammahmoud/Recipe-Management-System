from pydantic_settings import BaseSettings
from pydantic import ConfigDict


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    # App
    APP_VERSION: str = "1.0.0"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://user:password@postgres:5432/recipes"
    POSTGRES_DB: str = "recipes"

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # Milvus
    MILVUS_HOST: str = "milvus"
    MILVUS_PORT: int = 19530

    # JWT
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    FRONTEND_URL: str = "http://localhost:5173"

    # AI provider (one active at a time)
    AI_PROVIDER: str
    AI_MODEL: str
    OPENROUTER_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # Embedding service (internal Docker Compose service)
    EMBEDDING_BASE_URL: str = "http://embeddings:80"

    # Image storage
    STATIC_IMAGES_PATH: str = "/app/static/images"

    # AI rate-limiting & retry
    AI_DAILY_LIMIT: int = 100
    AI_RETRY_ATTEMPTS: int = 4
    AI_RETRY_MIN_WAIT: int = 4
    AI_RETRY_MAX_WAIT: int = 30
    AI_REQUEST_TIMEOUT: int = 30

    # Upload limits
    MAX_IMAGE_SIZE_MB: int = 10

    # Cache TTLs (seconds)
    NUTRITION_CACHE_TTL: int = 604800  # 7 days

    # Social import
    SUPADATA_API_KEY: str = ""

    # Opik LLM observability
    OPIK_BASE_URL: str = ""
    OPIK_PROJECT_NAME: str = "recipe-management"
    OPIK_ENABLED: bool = True

    # Feature flags
    FEATURE_AI_GENERATION: bool = True
    FEATURE_PUBLIC_SHARING: bool = True
    FEATURE_RECOMMENDATIONS: bool = True
    FEATURE_MILVUS_SEARCH: bool = True
    FEATURE_HYDE_SEARCH: bool = True
    FEATURE_RECIPE_QA: bool = True
    FEATURE_IMAGE_TO_RECIPE: bool = True
    FEATURE_URL_IMPORT: bool = True
    FEATURE_SOCIAL_IMPORT: bool = True
    FEATURE_IMAGE_SEARCH: bool = False

    @property
    def arq_redis_settings(self):
        """Build arq RedisSettings from the REDIS_URL."""
        from arq.connections import RedisSettings
        from urllib.parse import urlparse

        u = urlparse(self.REDIS_URL)
        return RedisSettings(
            host=u.hostname or "redis",
            port=u.port or 6379,
            database=int((u.path or "/0").lstrip("/")),
        )


settings = Settings()
