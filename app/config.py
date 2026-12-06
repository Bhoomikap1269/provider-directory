import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    env: str


def get_settings() -> Settings:
    return Settings(
        database_url=os.environ.get(
            "DATABASE_URL", "postgresql+psycopg://providers:providers@localhost:5432/providers"
        ),
        env=os.environ.get("APP_ENV", "development"),
    )
