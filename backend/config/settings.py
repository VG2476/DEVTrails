"""All configuration comes from environment variables (see .env.example)."""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True, extra="ignore")

    APP_ENV: str = "local"  # local | test | public
    APP_SECRET: str = ""

    MYSQL_HOST: str = "mysql"
    MYSQL_PORT_INTERNAL: int = 3306
    MYSQL_USER: str = "gigkavach"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "gigkavach"
    MYSQL_REPLICA_HOST: str = ""  # blank = no standby copy
    DB_POOL_SIZE: int = 10

    REDIS_HOST: str = "redis"
    REDIS_PORT_INTERNAL: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0

    ADMIN_EMAIL: str = "admin@gigkavach.local"
    ADMIN_PASSWORD: str = ""
    DEMO_EMAIL: str = "demo@gigkavach.local"
    DEMO_PASSWORD: str = ""

    PUBLIC_WEB_URL: str = "http://localhost:8080"
    ALLOWED_ORIGINS: str = "http://localhost:8080,http://localhost:3000"

    CHAT_CHANNEL: str = "simulator"  # simulator | telegram
    TELEGRAM_BOT_TOKEN: str = ""
    PAYMENT_GATEWAY: str = "mock"  # mock | razorpay
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_ACCOUNT_NUMBER: str = ""
    WEBHOOK_SECRET: str = ""

    LIVE_SIGNALS: bool = True  # False = never call outside services
    TOMORROW_IO_API_KEY: str = ""
    AQICN_API_TOKEN: str = ""

    @model_validator(mode="after")
    def _secure(self):
        if self.APP_ENV != "test" and len(self.APP_SECRET) < 32:
            raise ValueError("APP_SECRET must be at least 32 characters; run scripts/setup.sh")
        if self.APP_ENV == "public" and self.PAYMENT_GATEWAY != "mock":
            raise ValueError("The public demo must use the mock payment gateway")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
