"""
Application settings and configuration.

Uses pydantic-settings for environment variable management.
"""

from typing import Optional
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration settings.
    
    All settings can be overridden via environment variables.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # Application
    app_name: str = "IndexVol_Engine"
    app_version: str = "0.1.0"
    debug: bool = False
    
    # Database
    database_url: str = "postgresql://postgres:nesar2004@localhost:5432/IndexVol_Engine"
    
    # NSE Configuration
    nse_base_url: str = "https://www.nseindia.com"
    nse_option_chain_url: str = "https://www.nseindia.com/api/option-chain-indices"
    nse_user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    nse_request_timeout: int = 30
    nse_retry_attempts: int = 3
    nse_retry_delay: float = 2.0
    nse_cookies: Optional[str] = None
    
    # Market Parameters (India-specific)
    risk_free_rate: float = 0.065  # ~6.5% RBI reference rate
    trading_days_per_year: int = 252
    market_open_hour: int = 9
    market_open_minute: int = 15
    market_close_hour: int = 15
    market_close_minute: int = 30
    timezone: str = "Asia/Kolkata"
    
    # Data Cleaning Thresholds
    max_bid_ask_spread_pct: float = 0.20  # 20% max spread
    min_volume: int = 0  # Minimum volume filter
    min_open_interest: int = 0  # Minimum OI filter
    max_otm_pct: float = 0.30  # 30% OTM threshold
    
    # Instruments
    nifty_lot_size: int = 25
    banknifty_lot_size: int = 15
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4
    cors_origins: list[str] = [
        "http://localhost:3000", 
        "http://localhost:5173",
        "https://indexvol-frontend.onrender.com",
        "https://*.onrender.com"
    ]
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "console"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    
    Using lru_cache to avoid reading .env file on every access.
    """
    return Settings()


# Global settings instance
settings = get_settings()
