from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    supabase_url: str = ""
    supabase_service_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    api_token: str = ""
    poll_secret: str = ""
    frontend_origin: str = "http://localhost:5173"
    allowed_senders: str = ""
    gmail_credentials_json: str = ""
    gmail_token_json: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
