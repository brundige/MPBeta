from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///./mountainproject.db"
    mp_base_url: str = "https://www.mountainproject.com"
    max_concurrent_requests: int = 25
    scrape_delay_seconds: float = 0.1

    model_config = {"env_prefix": "MP_"}


settings = Settings()
