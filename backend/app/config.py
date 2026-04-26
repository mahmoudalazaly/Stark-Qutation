"""Application configuration loaded from environment variables."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+psycopg://stark:stark@db:5432/stark_quotations"

    # Security
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    # Bootstrap admin
    ADMIN_BOOTSTRAP_EMAIL: str = "admin@starktechnology.net"
    ADMIN_BOOTSTRAP_PASSWORD: str = "ChangeMe123!"

    # M365 / Entra ID SSO
    M365_TENANT_ID: str = ""
    M365_CLIENT_ID: str = ""
    M365_CLIENT_SECRET: str = ""
    M365_REDIRECT_URI: str = ""

    # Microsoft Graph Mail sender
    GRAPH_SENDER_UPN: str = ""

    # Company
    COMPANY_NAME: str = "Stark Technology"
    COMPANY_WEBSITE: str = "https://starktechnology.net"

    # CORS
    FRONTEND_ORIGIN: str = "http://localhost"

    # Storage
    STORAGE_DIR: str = "/app/storage"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def m365_enabled(self) -> bool:
        return bool(self.M365_TENANT_ID and self.M365_CLIENT_ID and self.M365_CLIENT_SECRET)

    @property
    def graph_mail_enabled(self) -> bool:
        return bool(self.m365_enabled and self.GRAPH_SENDER_UPN)


settings = Settings()
