"""
Data Cleaning and Validation Engine.

Filters unusable option quotes based on liquidity, arbitrage, and sanity rules.
"""

import logging
from datetime import datetime, date
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

from backend.config.settings import settings

logger = logging.getLogger(__name__)


class CleanFlag(str, Enum):
    """Cleaning status flags."""
    VALID = "VALID"
    ZERO_VOLUME = "ZERO_VOLUME"
    WIDE_SPREAD = "WIDE_SPREAD"
    ARBITRAGE_VIOLATION = "ARBITRAGE_VIOLATION"
    DEEP_OTM = "DEEP_OTM"
    INVALID_PRICE = "INVALID_PRICE"
    EXPIRED = "EXPIRED"
    MISSING_DATA = "MISSING_DATA"


@dataclass
class CleaningResult:
    """Result of cleaning validation for a single option."""
    raw_id: int
    is_valid: bool
    clean_flag: CleanFlag
    reason: Optional[str]
    clean_price: Optional[float]


class OptionDataCleaner:
    """
    Cleans and validates option chain data.
    
    Cleaning Rules:
    1. Remove zero-volume options
    2. Remove options with bid-ask spread > threshold
    3. Remove options violating no-arbitrage bounds
    4. Remove deep OTM options with no trades
    5. Validate price sanity
    """
    
    def __init__(
        self,
        max_spread_pct: float = None,
        min_volume: int = None,
        min_oi: int = None,
        max_otm_pct: float = None,
    ):
        """
        Initialize cleaner with configurable thresholds.
        
        Args:
            max_spread_pct: Maximum bid-ask spread as percentage (default from settings)
            min_volume: Minimum volume filter (default from settings)
            min_oi: Minimum open interest filter (default from settings)
            max_otm_pct: Maximum OTM percentage for filtering (default from settings)
        """
        self.max_spread_pct = max_spread_pct or settings.max_bid_ask_spread_pct
        self.min_volume = min_volume if min_volume is not None else settings.min_volume
        self.min_oi = min_oi if min_oi is not None else settings.min_open_interest
        self.max_otm_pct = max_otm_pct or settings.max_otm_pct
    
    def clean_option(
        self,
        raw_id: int,
        strike: float,
        option_type: str,
        spot_price: float,
        last_price: Optional[float],
        bid_price: Optional[float],
        ask_price: Optional[float],
        volume: Optional[int],
        open_interest: Optional[int],
        expiry: date,
        current_date: date = None,
    ) -> CleaningResult:
        """
        Validate and clean a single option record.
        
        Args:
            raw_id: ID of raw option record
            strike: Strike price
            option_type: CE or PE
            spot_price: Current spot price
            last_price: Last traded price
            bid_price: Best bid price
            ask_price: Best ask price
            volume: Trading volume
            open_interest: Open interest
            expiry: Expiry date
            current_date: Current date (defaults to today)
            
        Returns:
            CleaningResult with validation status
        """
        current_date = current_date or date.today()
        
        # Check for expiry
        if expiry < current_date:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.EXPIRED,
                reason=f"Option expired on {expiry}",
                clean_price=None,
            )
        
        # Check for missing price data
        if last_price is None and bid_price is None and ask_price is None:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.MISSING_DATA,
                reason="No price data available",
                clean_price=None,
            )
        
        # Check for invalid prices
        if last_price is not None and last_price < 0:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.INVALID_PRICE,
                reason="Negative last price",
                clean_price=None,
            )
        
        # Check volume filter
        vol = volume or 0
        if vol < self.min_volume and self.min_volume > 0:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.ZERO_VOLUME,
                reason=f"Volume {vol} below minimum {self.min_volume}",
                clean_price=None,
            )
        
        # Check bid-ask spread
        spread_result = self._check_bid_ask_spread(bid_price, ask_price, last_price)
        if spread_result:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.WIDE_SPREAD,
                reason=spread_result,
                clean_price=None,
            )
        
        # Check arbitrage bounds
        arb_result = self._check_arbitrage_bounds(
            strike, option_type, spot_price, last_price, bid_price, ask_price
        )
        if arb_result:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.ARBITRAGE_VIOLATION,
                reason=arb_result,
                clean_price=None,
            )
        
        # Check deep OTM
        otm_result = self._check_deep_otm(strike, option_type, spot_price, vol, open_interest)
        if otm_result:
            return CleaningResult(
                raw_id=raw_id,
                is_valid=False,
                clean_flag=CleanFlag.DEEP_OTM,
                reason=otm_result,
                clean_price=None,
            )
        
        # Calculate clean price (mid-price if available, else last price)
        clean_price = self._calculate_clean_price(last_price, bid_price, ask_price)
        
        return CleaningResult(
            raw_id=raw_id,
            is_valid=True,
            clean_flag=CleanFlag.VALID,
            reason=None,
            clean_price=clean_price,
        )
    
    def _check_bid_ask_spread(
        self,
        bid_price: Optional[float],
        ask_price: Optional[float],
        last_price: Optional[float],
    ) -> Optional[str]:
        """Check if bid-ask spread exceeds threshold."""
        if bid_price is None or ask_price is None:
            return None  # Can't check spread
        
        if bid_price <= 0:
            return None  # Invalid bid
        
        spread = ask_price - bid_price
        spread_pct = spread / bid_price
        
        if spread_pct > self.max_spread_pct:
            return f"Bid-ask spread {spread_pct:.1%} exceeds max {self.max_spread_pct:.1%}"
        
        return None
    
    def _check_arbitrage_bounds(
        self,
        strike: float,
        option_type: str,
        spot_price: float,
        last_price: Optional[float],
        bid_price: Optional[float],
        ask_price: Optional[float],
    ) -> Optional[str]:
        """
        Check for no-arbitrage bound violations.
        
        For calls: C >= max(0, S - K)  (intrinsic value)
        For puts:  P >= max(0, K - S)  (intrinsic value)
        
        Also: C <= S (call can't exceed spot)
              P <= K (put can't exceed strike)
        """
        price = last_price or bid_price or ask_price
        if price is None:
            return None
        
        if option_type == "CE":
            intrinsic = max(0, spot_price - strike)
            
            # Call premium should be >= intrinsic value
            if price < intrinsic * 0.95:  # Allow 5% tolerance
                return f"Call price {price:.2f} below intrinsic {intrinsic:.2f}"
            
            # Call can't exceed spot price
            if price > spot_price * 1.05:  # Allow 5% tolerance
                return f"Call price {price:.2f} exceeds spot {spot_price:.2f}"
                
        elif option_type == "PE":
            intrinsic = max(0, strike - spot_price)
            
            # Put premium should be >= intrinsic value
            if price < intrinsic * 0.95:  # Allow 5% tolerance
                return f"Put price {price:.2f} below intrinsic {intrinsic:.2f}"
            
            # Put can't exceed strike price
            if price > strike * 1.05:  # Allow 5% tolerance
                return f"Put price {price:.2f} exceeds strike {strike:.2f}"
        
        return None
    
    def _check_deep_otm(
        self,
        strike: float,
        option_type: str,
        spot_price: float,
        volume: int,
        open_interest: Optional[int],
    ) -> Optional[str]:
        """Check for deep OTM options with no liquidity."""
        # Calculate moneyness
        if option_type == "CE":
            otm_pct = (strike - spot_price) / spot_price
        else:  # PE
            otm_pct = (spot_price - strike) / spot_price
        
        # Only filter if deep OTM
        if otm_pct <= self.max_otm_pct:
            return None
        
        # Deep OTM - check for liquidity
        oi = open_interest or 0
        
        if volume == 0 and oi < 100:
            return f"Deep OTM ({otm_pct:.1%}) with no volume and low OI ({oi})"
        
        return None
    
    def _calculate_clean_price(
        self,
        last_price: Optional[float],
        bid_price: Optional[float],
        ask_price: Optional[float],
    ) -> Optional[float]:
        """Calculate clean price (mid-price preferred)."""
        # Use mid-price if both bid and ask available
        if bid_price is not None and ask_price is not None and bid_price > 0:
            return (bid_price + ask_price) / 2
        
        # Fall back to last price
        if last_price is not None:
            return last_price
        
        # Use available quote
        return ask_price or bid_price


class DataCleaningService:
    """
    Service for cleaning option chain data in database.
    """
    
    def __init__(self, db_session=None):
        self.cleaner = OptionDataCleaner()
        self.db_session = db_session
    
    def clean_raw_records(
        self,
        instrument_id: Optional[int] = None,
        timestamp: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Clean raw option chain records and persist results.
        
        Args:
            instrument_id: Optional filter by instrument
            timestamp: Optional filter by timestamp
            
        Returns:
            Summary of cleaning results
        """
        from backend.db.models import OptionChainRaw, OptionChainClean
        
        result = {
            "processed": 0,
            "valid": 0,
            "invalid": 0,
            "by_flag": {},
            "errors": [],
        }
        
        if not self.db_session:
            result["errors"].append("No database session provided")
            return result
        
        # Build query
        query = self.db_session.query(OptionChainRaw)
        
        if instrument_id:
            query = query.filter(OptionChainRaw.instrument_id == instrument_id)
        
        if timestamp:
            query = query.filter(OptionChainRaw.timestamp == timestamp)
        
        # Filter out already cleaned records
        query = query.outerjoin(OptionChainClean).filter(OptionChainClean.id == None)
        
        raw_records = query.all()
        logger.info(f"Found {len(raw_records)} raw records to clean")
        
        for raw in raw_records:
            try:
                cleaning_result = self.cleaner.clean_option(
                    raw_id=raw.id,
                    strike=raw.strike,
                    option_type=raw.option_type,
                    spot_price=raw.spot_price,
                    last_price=raw.last_price,
                    bid_price=raw.bid_price,
                    ask_price=raw.ask_price,
                    volume=raw.volume,
                    open_interest=raw.open_interest,
                    expiry=raw.expiry,
                    current_date=raw.timestamp.date() if raw.timestamp else None,  # Use data date, not today
                )
                
                # Create clean record
                clean_record = OptionChainClean(
                    raw_id=raw.id,
                    is_valid=cleaning_result.is_valid,
                    clean_flag=cleaning_result.clean_flag.value,
                    reason=cleaning_result.reason,
                    clean_price=cleaning_result.clean_price,
                )
                self.db_session.add(clean_record)
                
                result["processed"] += 1
                if cleaning_result.is_valid:
                    result["valid"] += 1
                else:
                    result["invalid"] += 1
                
                # Track by flag
                flag = cleaning_result.clean_flag.value
                result["by_flag"][flag] = result["by_flag"].get(flag, 0) + 1
                
            except Exception as e:
                logger.warning(f"Error cleaning record {raw.id}: {e}")
                result["errors"].append(str(e))
        
        self.db_session.commit()
        logger.info(f"Cleaned {result['processed']} records: {result['valid']} valid, {result['invalid']} invalid")
        
        return result
