from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    azure_openai_base_url: str
    azure_openai_api_key: str
    azure_openai_embedding_model: str
    azure_openai_chat_model: str

    azure_search_endpoint: str
    azure_search_api_key: str
    azure_search_index_name: str = "enterprise-pdf-index"

    database_url: str

    azure_tenant_id: str
    azure_api_audience: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


settings = Settings()