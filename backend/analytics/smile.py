"""
Volatility Smile Construction.

Builds IV vs strike curves per expiry using interpolation.
"""

import logging
from datetime import date
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline, interp1d

from backend.config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class SmilePoint:
    """Single point on volatility smile."""
    strike: float
    iv: float
    option_type: str  # CE or PE
    delta: Optional[float] = None
    volume: Optional[int] = None
    open_interest: Optional[int] = None


@dataclass
class VolatilitySmile:
    """Volatility smile for a single expiry."""
    expiry: date
    spot_price: float
    days_to_expiry: int
    atm_strike: float
    atm_vol: float
    strikes: np.ndarray
    ivs: np.ndarray
    interpolator: Optional[CubicSpline] = None
    
    def get_iv(self, strike: float) -> Optional[float]:
        """Get interpolated IV for a strike."""
        if self.interpolator is None:
            return None
        
        # Clamp to valid range
        strike = max(self.strikes.min(), min(self.strikes.max(), strike))
        return float(self.interpolator(strike))
    
    def get_skew(self, delta_width: float = 0.25) -> Optional[float]:
        """
        Calculate skew (25-delta put IV - 25-delta call IV).
        
        Simplified: uses strikes at ±delta_width * spot from ATM.
        """
        put_strike = self.atm_strike * (1 - delta_width)
        call_strike = self.atm_strike * (1 + delta_width)
        
        put_iv = self.get_iv(put_strike)
        call_iv = self.get_iv(call_strike)
        
        if put_iv is None or call_iv is None:
            return None
        
        return put_iv - call_iv
    
    def get_butterfly(self) -> Optional[float]:
        """
        Calculate butterfly (wings average - ATM).
        
        Measures convexity of the smile.
        """
        put_strike = self.atm_strike * 0.95
        call_strike = self.atm_strike * 1.05
        
        put_iv = self.get_iv(put_strike)
        call_iv = self.get_iv(call_strike)
        
        if put_iv is None or call_iv is None:
            return None
        
        wings_avg = (put_iv + call_iv) / 2
        return wings_avg - self.atm_vol


class SmileBuilder:
    """
    Builds volatility smiles from option IV data.
    
    Features:
    - CE/PE consistency handling
    - Cubic spline interpolation
    - Outlier filtering
    - ATM volatility extraction
    """
    
    def __init__(
        self,
        min_points: int = 5,
        max_otm_pct: float = 0.30,
        outlier_std: float = 3.0,
    ):
        """
        Initialize smile builder.
        
        Args:
            min_points: Minimum data points for interpolation
            max_otm_pct: Maximum OTM percentage to include
            outlier_std: Standard deviations for outlier detection
        """
        self.min_points = min_points
        self.max_otm_pct = max_otm_pct
        self.outlier_std = outlier_std
    
    def build_smile(
        self,
        points: List[SmilePoint],
        expiry: date,
        spot_price: float,
        reference_date: date = None,
    ) -> Optional[VolatilitySmile]:
        """
        Build volatility smile from data points.
        
        Args:
            points: List of SmilePoint objects
            expiry: Expiry date
            spot_price: Current spot price
            reference_date: Date to calculate expiry from (default: relative to expiry)
            
        Returns:
            VolatilitySmile or None if insufficient data
        """
        if len(points) < self.min_points:
            logger.warning(f"Insufficient points ({len(points)}) for smile construction")
            return None
        
        # Separate CE and PE
        calls = [p for p in points if p.option_type == "CE" and p.iv is not None and p.iv > 0]
        puts = [p for p in points if p.option_type == "PE" and p.iv is not None and p.iv > 0]
        
        # Merge using OTM options (more liquid)
        # Use puts for strikes < spot, calls for strikes > spot
        merged_points = []
        
        for p in puts:
            if p.strike <= spot_price:  # OTM puts
                merged_points.append(p)
        
        for c in calls:
            if c.strike >= spot_price:  # OTM calls
                merged_points.append(c)
        
        # Add ATM from both if available
        atm_strike = self._find_atm_strike(spot_price, calls + puts)
        
        if len(merged_points) < self.min_points:
            # Fall back to using all points
            merged_points = [p for p in points if p.iv is not None and p.iv > 0]
        
        if len(merged_points) < self.min_points:
            logger.warning("Still insufficient points after merge")
            return None
        
        # Filter outliers
        merged_points = self._filter_outliers(merged_points)
        
        if len(merged_points) < self.min_points:
            logger.warning("Insufficient points after outlier filtering")
            return None
        
        # Sort by strike
        merged_points.sort(key=lambda p: p.strike)
        
        # Extract arrays
        strikes = np.array([p.strike for p in merged_points])
        ivs = np.array([p.iv for p in merged_points])
        
        # Remove duplicates
        unique_strikes, unique_indices = np.unique(strikes, return_index=True)
        strikes = unique_strikes
        ivs = ivs[unique_indices]
        
        # Build interpolator
        try:
            interpolator = CubicSpline(strikes, ivs, bc_type='natural')
        except Exception as e:
            logger.error(f"Failed to build spline: {e}")
            return None
        
        # Calculate ATM vol
        atm_vol = float(interpolator(atm_strike)) if atm_strike is not None else float(np.median(ivs))
        
        # Calculate days to expiry - CRITICAL for historical replay
        ref_date = reference_date or date.today()
        days_to_expiry = (expiry - ref_date).days
        
        return VolatilitySmile(
            expiry=expiry,
            spot_price=spot_price,
            days_to_expiry=days_to_expiry,
            atm_strike=atm_strike or spot_price,
            atm_vol=atm_vol,
            strikes=strikes,
            ivs=ivs,
            interpolator=interpolator,
        )
    
    def _find_atm_strike(self, spot_price: float, points: List[SmilePoint]) -> Optional[float]:
        """Find the closest strike to ATM."""
        if not points:
            return None
        
        strikes = [p.strike for p in points]
        closest = min(strikes, key=lambda k: abs(k - spot_price))
        return closest
    
    def _filter_outliers(self, points: List[SmilePoint]) -> List[SmilePoint]:
        """Remove statistical outliers from IV data."""
        if len(points) < 5:
            return points
        
        ivs = np.array([p.iv for p in points])
        mean_iv = np.mean(ivs)
        std_iv = np.std(ivs)
        
        if std_iv < 0.01:  # Very uniform, no filtering needed
            return points
        
        filtered = []
        for p in points:
            z_score = abs(p.iv - mean_iv) / std_iv
            if z_score <= self.outlier_std:
                filtered.append(p)
        
        return filtered


class SmileService:
    """
    Service for building and storing volatility smiles.
    """
    
    def __init__(self, db_session=None):
        self.builder = SmileBuilder()
        self.db_session = db_session
    
    def build_smiles_for_instrument(
        self,
        instrument_id: int,
        as_of_date: date = None,
    ) -> Dict[date, VolatilitySmile]:
        """
        Build volatility smiles for all expiries of an instrument.
        
        Args:
            instrument_id: Instrument ID
            as_of_date: Date for data (defaults to valid latest data date if None)
            
        Returns:
            Dictionary mapping expiry date to VolatilitySmile
        """
        from backend.db.models import OptionChainRaw, OptionChainClean, OptionIVGreeks
        from sqlalchemy import func
        
        if not self.db_session:
            logger.error("No database session provided")
            return {}
        
        # If no date provided, find the LATEST available date in the DB
        if as_of_date is None:
            latest_date_query = (
                self.db_session.query(func.max(func.date(OptionChainRaw.timestamp)))
                .filter(OptionChainRaw.instrument_id == instrument_id)
                .scalar()
            )
            if latest_date_query:
                as_of_date = latest_date_query
            else:
                as_of_date = date.today() # Fallback
                
        # Get latest data for the date
        subq = (
            self.db_session.query(
                OptionChainRaw.expiry,
                OptionChainRaw.strike,
                OptionChainRaw.option_type,
                func.max(OptionChainRaw.timestamp).label('max_ts')
            )
            .filter(OptionChainRaw.instrument_id == instrument_id)
            .filter(func.date(OptionChainRaw.timestamp) == as_of_date)
            .group_by(OptionChainRaw.expiry, OptionChainRaw.strike, OptionChainRaw.option_type)
            .subquery()
        )
        
        # Join with IV data
        query = (
            self.db_session.query(
                OptionChainRaw,
                OptionChainClean,
                OptionIVGreeks,
            )
            .join(OptionChainClean, OptionChainClean.raw_id == OptionChainRaw.id)
            .join(OptionIVGreeks, OptionIVGreeks.clean_id == OptionChainClean.id)
            .join(
                subq,
                (OptionChainRaw.expiry == subq.c.expiry) &
                (OptionChainRaw.strike == subq.c.strike) &
                (OptionChainRaw.option_type == subq.c.option_type) &
                (OptionChainRaw.timestamp == subq.c.max_ts)
            )
            .filter(OptionChainClean.is_valid == True)
            .filter(OptionIVGreeks.implied_vol.isnot(None))
        )
        
        records = query.all()
        logger.info(f"Found {len(records)} IV records for smile construction on {as_of_date}")
        
        # Group by expiry
        expiry_groups: Dict[date, List[SmilePoint]] = {}
        spot_price = None
        
        for raw, clean, iv in records:
            if spot_price is None:
                spot_price = raw.spot_price
            
            if raw.expiry not in expiry_groups:
                expiry_groups[raw.expiry] = []
            
            expiry_groups[raw.expiry].append(SmilePoint(
                strike=raw.strike,
                iv=iv.implied_vol,
                option_type=raw.option_type,
                delta=iv.delta,
                volume=raw.volume,
                open_interest=raw.open_interest,
            ))
        
        # Build smiles
        smiles = {}
        for expiry, points in expiry_groups.items():
            # Pass as_of_date as reference_date to ensure correct DTE calculation
            smile = self.builder.build_smile(points, expiry, spot_price, reference_date=as_of_date)
            if smile is not None:
                smiles[expiry] = smile
        
        return smiles
    
    def get_smile_data_for_api(
        self,
        instrument_id: int,
        expiry: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get smile data formatted for API response.
        
        Returns list of strike/IV pairs per expiry.
        """
        smiles = self.build_smiles_for_instrument(instrument_id)
        
        result = []
        for exp, smile in smiles.items():
            if expiry is not None and exp != expiry:
                continue
            
            result.append({
                "expiry": exp.isoformat(),
                "days_to_expiry": smile.days_to_expiry,
                "atm_strike": smile.atm_strike,
                "atm_vol": smile.atm_vol,
                "skew": smile.get_skew(),
                "butterfly": smile.get_butterfly(),
                "strikes": smile.strikes.tolist(),
                "ivs": smile.ivs.tolist(),
            })
        
        return sorted(result, key=lambda x: x["days_to_expiry"])
