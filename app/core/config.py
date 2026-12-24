from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    app_name: str = "Role-Based Document Q&A Assistant"
    environment: str = "development"  
    debug: bool = False  

    database_url: SecretStr

    secret_key: SecretStr  
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    rate_limit_enabled: bool = True
    max_upload_mb: int = 5
    chunk_size_chars: int  # roughly 500 tokens of english
    chunk_overlap_chars: int  # smaller than chunk_size_chars
    gemini_api_key: SecretStr | None = None
    embedding_provider: str = "gemini"
    embedding_model: str
    embedding_dimensions: int
    embedding_batch_size: int

    retrieval_top_k: int = 5  
    retrieval_candidates: int = 20  
    rrf_k: int = 60

    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.5-flash"  
    llm_max_output_tokens: int = 2048  
    llm_temperature: float | None = None  
    answer_min_similarity: float 

    llm_thinking_level: Literal["minimal", "low", "medium", "high"] | None = None 
    agent_enabled: bool = True
    agent_planner_thinking_level: Literal["minimal", "low", "medium", "high"] | None = "low"

    ticket_daily_limit: int = 10  # tickets a user may create per UTC day
    action_ttl_minutes: int = 10  # how long a proposal stays valid

    user_daily_token_limit: int 
    global_daily_token_limit: int
    llm_cost_per_million_input_usd: float 
    llm_cost_per_million_output_usd: float



    seed_demo_password: SecretStr | None = None  

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("secret_key")
    @classmethod
    def secret_key_must_be_long(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()