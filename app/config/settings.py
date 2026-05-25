from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str

    SECRET_KEY: str = Field(min_length=32)
    WEBHOOK_SECRET_KEY: str = Field(min_length=16)

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    ENV: str = "development"
    DEBUG: bool = False

    RATE_LIMIT_LOGIN_PER_MINUTE: int = 5
    RATE_LIMIT_WEBHOOK_PER_MINUTE: int = 60

    CORS_ALLOWED_ORIGINS: str = ""

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"


settings = Settings()
