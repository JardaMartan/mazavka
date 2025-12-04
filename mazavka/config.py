"""Configuration management for the Webex bot."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Bot configuration from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Webex credentials
    webex_bot_token: str
    webex_bot_email: str

    # Logging
    log_level: str = "INFO"

    # Webex API base URL
    webex_api_base: str = "https://webexapis.com/v1"

    # OAuth app credentials for integrations
    webex_client_id: str | None = None
    webex_client_secret: str | None = None
    webex_redirect_uri: str | None = None
    oauth_host: str = "0.0.0.0"
    oauth_port: int = 8080
    token_store_path: str = "data/tokens.json"


settings = Settings()
