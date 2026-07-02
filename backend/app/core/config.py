from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://ctuser:ctpassword@postgres:5432/ctplatform"
    POSTGRES_USER: str = "ctuser"
    POSTGRES_PASSWORD: str = "ctpassword"
    POSTGRES_DB: str = "ctplatform"

    JWT_SECRET_KEY: str = "change-this-to-32+-random-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    CT_DATA_PATH: str = "/data/ct_files"
    ANNOTATIONS_PATH: str = "/data/annotations"

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8080
    FRONTEND_PORT: int = 3000
    BACKEND_URL: str = "http://backend:8080"
    PUBLIC_BACKEND_URL: str = "http://localhost:8081"
    STORAGE_SECRET: str = "change-this-secret"


settings = Settings()
