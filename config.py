from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mode: str = "DEV"
    docs_user: str = "admin"
    docs_password: str = "admin"
    jwt_secret: str = "secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60


settings = Settings()
_mode = settings.mode.upper()
if _mode not in ("DEV", "PROD"):
    raise RuntimeError("MODE must be DEV or PROD")
settings.mode = _mode
