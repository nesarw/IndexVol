"""
Pydantic schemas for API request/response validation.
"""

from datetime import date, datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field


# ============= Base Schemas =============

class InstrumentBase(BaseModel):
    """Base instrument schema."""
    symbol: str
    exchange: str = "NSE"
    instrument_type: str = "INDEX"
    lot_size: int


class InstrumentResponse(InstrumentBase):
    """Instrument response with ID."""
    id: int
    is_active: bool = True
    
    class Config:
        from_attributes = True


# ============= Option Chain Schemas =============

class OptionChainRawResponse(BaseModel):
    """Raw option chain data response."""
    id: int
    instrument_id: int
    timestamp: datetime
    expiry: date
    strike: float
    option_type: str
    last_price: Optional[float]
    bid_price: Optional[float]
    ask_price: Optional[float]
    volume: Optional[int]
    open_interest: Optional[int]
    spot_price: float
    
    class Config:
        from_attributes = True


class OptionChainCleanResponse(BaseModel):
    """Cleaned option chain data response."""
    id: int
    raw_id: int
    is_valid: bool
    clean_flag: str
    reason: Optional[str]
    clean_price: Optional[float]
    
    # Include raw data
    strike: float
    option_type: str
    expiry: date
    spot_price: float
    
    class Config:
        from_attributes = True


# ============= IV & Greeks Schemas =============

class IVGreeksResponse(BaseModel):
    """IV and Greeks response."""
    clean_id: int
    strike: float
    option_type: str
    expiry: date
    spot_price: float
    
    implied_vol: Optional[float]
    delta: Optional[float]
    gamma: Optional[float]
    vega: Optional[float]
    theta: Optional[float]
    rho: Optional[float]
    
    risk_free_rate: float
    time_to_expiry: float
    converged: bool
    
    class Config:
        from_attributes = True


class IVSummaryResponse(BaseModel):
    """Summary of IV data."""
    instrument_id: int
    symbol: str
    spot_price: float
    timestamp: datetime
    total_options: int
    valid_options: int
    atm_call_iv: Optional[float]
    atm_put_iv: Optional[float]


# ============= Volatility Surface Schemas =============

class SmileDataResponse(BaseModel):
    """Single expiry smile data."""
    expiry: str
    days_to_expiry: int
    atm_strike: float
    atm_vol: float
    skew: Optional[float]
    butterfly: Optional[float]
    strikes: List[float]
    ivs: List[float]


class SurfaceDataResponse(BaseModel):
    """Complete volatility surface data."""
    instrument_id: int
    snapshot_date: str
    spot_price: float
    atm_vol: float
    skew_25d: Optional[float]
    term_slope: Optional[float]
    strikes: List[float]
    expiries: List[float]  # Days to expiry
    iv_matrix: List[List[float]]


# ============= Analytics Schemas =============

class ATMTermStructureResponse(BaseModel):
    """ATM volatility term structure."""
    spot_price: float
    atm_strike: float
    expiries: List[int]  # Days to expiry
    vols: List[float]
    slope: Optional[float]
    is_contango: bool


class SkewMetricsResponse(BaseModel):
    """Skew metrics for an expiry."""
    expiry: str
    days_to_expiry: int
    skew_25d: float
    skew_10d: Optional[float]
    butterfly: Optional[float]
    risk_reversal: Optional[float]


class VolRegimeResponse(BaseModel):
    """Volatility regime analysis."""
    current_atm_vol: float
    historical_percentile: Optional[float]
    regime: str
    vol_of_vol: Optional[float]
    zscore: Optional[float]


class VegaExposureResponse(BaseModel):
    """Vega exposure by expiry."""
    expiry: str
    days_to_expiry: int
    total_vega: float
    call_vega: float
    put_vega: float


# ============= Request Schemas =============

class OptionChainQueryParams(BaseModel):
    """Query parameters for option chain endpoints."""
    symbol: str = "NIFTY"
    expiry: Optional[date] = None
    option_type: Optional[str] = None
    min_strike: Optional[float] = None
    max_strike: Optional[float] = None


class PaginationParams(BaseModel):
    """Pagination parameters."""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=500)


# ============= Paginated Response =============

class PaginatedResponse(BaseModel):
    """Generic paginated response."""
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


# ============= Ingestion Schemas =============

class IngestionRequest(BaseModel):
    """Request to trigger data ingestion."""
    symbol: str = "NIFTY"


class IngestionResponse(BaseModel):
    """Response from data ingestion."""
    symbol: str
    timestamp: str
    success: bool
    records_fetched: int
    records_saved: int
    error: Optional[str]


# ============= Health Check =============

class HealthCheckResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    database: str
    timestamp: str
