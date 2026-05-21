from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
import json


class Settings(BaseSettings):
    DATABASE_URL: str

    REDIS_URL: str = "redis://localhost:6379"

    JWT_SECRET: str = "changeme"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    ROLE: str = "primary"
    PORT: int = 8000
    REPLICA_URL: str = "http://localhost:8001"

    CORS_ORIGINS: str = "http://localhost:5173"
    
    @property
    def SECRET_KEY(self) -> str:
        return self.JWT_SECRET
    
    @property
    def ALGORITHM(self) -> str:
        return self.JWT_ALGORITHM

    @property
    def cors_origins(self) -> List[str]:
        value = self.CORS_ORIGINS.strip()
        if not value:
            return []

        if value.startswith("["):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            except json.JSONDecodeError:
                pass

        return [origin.strip() for origin in value.split(",") if origin.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()