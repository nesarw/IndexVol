"""
SQLAlchemy ORM models for Indian Options Volatility Surface Platform.

Tables:
- instruments: Underlying instruments (NIFTY, BANKNIFTY)
- option_chain_raw: Raw option chain data from NSE
- option_chain_clean: Cleaned and validated option data
- option_iv_greeks: Implied volatility and Greeks
- vol_surface_snapshot: Daily volatility surface snapshots
"""

from datetime import datetime, date
from typing import Optional
from decimal import Decimal

from sqlalchemy import (
    String, Integer, Float, DateTime, Date, Boolean, 
    ForeignKey, Text, Index, Enum as SQLEnum
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Instrument(Base):
    """
    Underlying instruments table.
    
    Stores information about tradeable instruments (NIFTY 50, BANKNIFTY).
    """
    __tablename__ = "instruments"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False, default="NSE")
    instrument_type: Mapped[str] = mapped_column(String(20), nullable=False, default="INDEX")
    lot_size: Mapped[int] = mapped_column(Integer, nullable=False)
    tick_size: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    option_chains: Mapped[list["OptionChainRaw"]] = relationship(back_populates="instrument")
    vol_surfaces: Mapped[list["VolSurfaceSnapshot"]] = relationship(back_populates="instrument")
    
    def __repr__(self) -> str:
        return f"<Instrument(symbol={self.symbol}, exchange={self.exchange})>"


class OptionChainRaw(Base):
    """
    Raw option chain data from NSE.
    
    Stores unprocessed option chain snapshots with full payload.
    """
    __tablename__ = "option_chain_raw"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id"), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    expiry: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    strike: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    option_type: Mapped[str] = mapped_column(String(2), nullable=False)  # CE or PE
    
    # Price data
    last_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bid_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ask_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bid_qty: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ask_qty: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Volume data
    volume: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    open_interest: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    change_in_oi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Underlying data
    spot_price: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Raw payload for debugging/auditing
    raw_payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    instrument: Mapped["Instrument"] = relationship(back_populates="option_chains")
    clean_record: Mapped[Optional["OptionChainClean"]] = relationship(back_populates="raw_record", uselist=False)
    
    # Indexes for common queries
    __table_args__ = (
        Index("ix_option_chain_raw_instrument_expiry", "instrument_id", "expiry"),
        Index("ix_option_chain_raw_timestamp_strike", "timestamp", "strike"),
    )
    
    def __repr__(self) -> str:
        return f"<OptionChainRaw(strike={self.strike}, type={self.option_type}, expiry={self.expiry})>"


class OptionChainClean(Base):
    """
    Cleaned and validated option chain data.
    
    Links to raw data with cleaning flags and reasons.
    """
    __tablename__ = "option_chain_clean"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    raw_id: Mapped[int] = mapped_column(Integer, ForeignKey("option_chain_raw.id"), unique=True, nullable=False, index=True)
    
    # Cleaning status
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    clean_flag: Mapped[str] = mapped_column(String(50), nullable=False, default="VALID")
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Cleaned price (mid-price or adjusted)
    clean_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    raw_record: Mapped["OptionChainRaw"] = relationship(back_populates="clean_record")
    iv_greeks: Mapped[Optional["OptionIVGreeks"]] = relationship(back_populates="clean_record", uselist=False)
    
    def __repr__(self) -> str:
        return f"<OptionChainClean(raw_id={self.raw_id}, valid={self.is_valid}, flag={self.clean_flag})>"


class OptionIVGreeks(Base):
    """
    Implied Volatility and Greeks for validated options.
    
    Computed using Black-Scholes-Merton model.
    """
    __tablename__ = "option_iv_greeks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clean_id: Mapped[int] = mapped_column(Integer, ForeignKey("option_chain_clean.id"), unique=True, nullable=False, index=True)
    
    # Implied Volatility
    implied_vol: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    iv_bid: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    iv_ask: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # Greeks
    delta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gamma: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vega: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    theta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rho: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # Model inputs used
    risk_free_rate: Mapped[float] = mapped_column(Float, nullable=False)
    time_to_expiry: Mapped[float] = mapped_column(Float, nullable=False)  # In years
    
    # Computation metadata
    model_used: Mapped[str] = mapped_column(String(50), nullable=False, default="BLACK_SCHOLES")
    convergence_flag: Mapped[bool] = mapped_column(Boolean, default=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    clean_record: Mapped["OptionChainClean"] = relationship(back_populates="iv_greeks")
    
    def __repr__(self) -> str:
        return f"<OptionIVGreeks(clean_id={self.clean_id}, iv={self.implied_vol:.4f if self.implied_vol else 'N/A'})>"


class VolSurfaceSnapshot(Base):
    """
    Daily volatility surface snapshots.
    
    Stores interpolated volatility surface data.
    """
    __tablename__ = "vol_surface_snapshot"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id"), nullable=False, index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    snapshot_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    
    # Surface construction method
    surface_method: Mapped[str] = mapped_column(String(50), nullable=False, default="CUBIC_SPLINE")
    
    # Surface data as JSON
    # Structure: {
    #   "strikes": [...],
    #   "expiries": [...],  // days to expiry
    #   "iv_matrix": [[...], [...], ...],  // 2D matrix
    #   "atm_vol": float,
    #   "metadata": {...}
    # }
    surface_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    
    # Summary metrics
    atm_vol: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    skew_25d: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    term_slope: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    instrument: Mapped["Instrument"] = relationship(back_populates="vol_surfaces")
    
    # Unique constraint on instrument + date + time
    __table_args__ = (
        Index("ix_vol_surface_instrument_date", "instrument_id", "snapshot_date"),
    )
    
    def __repr__(self) -> str:
        return f"<VolSurfaceSnapshot(instrument_id={self.instrument_id}, date={self.snapshot_date})>"
