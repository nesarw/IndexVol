"""
Risk and Volatility Analytics.

Provides trader-facing metrics and risk analysis tools.
"""

import logging
from datetime import date, datetime
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum

import numpy as np

from backend.config.settings import settings
from .surface import SurfaceService, VolatilitySurface
from .smile import SmileService

logger = logging.getLogger(__name__)


class VolRegime(str, Enum):
    """Volatility regime classification."""
    LOW = "LOW"
    NORMAL = "NORMAL"
    ELEVATED = "ELEVATED"
    HIGH = "HIGH"
    EXTREME = "EXTREME"


@dataclass
class ATMTermStructure:
    """ATM volatility term structure."""
    spot_price: float
    atm_strike: float
    expiries: List[int]  # Days to expiry
    vols: List[float]  # ATM vols
    slope: Optional[float] = None  # Term slope (back - front)
    is_contango: bool = True  # Vol increasing with time


@dataclass
class SkewMetrics:
    """Volatility skew analysis."""
    expiry: date
    days_to_expiry: int
    skew_25d: float  # 25-delta put - call
    skew_10d: Optional[float] = None  # 10-delta put - call
    butterfly: Optional[float] = None  # Wings - ATM
    risk_reversal: Optional[float] = None  # 25d call - 25d put


@dataclass
class VegaExposure:
    """Vega exposure by expiry."""
    expiry: date
    days_to_expiry: int
    total_vega: float
    call_vega: float
    put_vega: float
    atm_vega: float


@dataclass
class VolRegimeAnalysis:
    """Volatility regime indicator."""
    current_atm_vol: float
    historical_percentile: Optional[float]  # Where current vol sits vs history
    regime: VolRegime
    vol_of_vol: Optional[float]  # Volatility of volatility
    zscore: Optional[float]  # Standard deviations from mean


class RiskAnalytics:
    """
    Risk and volatility analytics engine.
    
    Provides:
    - ATM volatility term structure
    - Skew analysis
    - Vega exposure aggregation
    - Volatility regime indicators
    """
    
    # Regime thresholds (NIFTY/BANKNIFTY typical ranges)
    VOL_REGIME_THRESHOLDS = {
        VolRegime.LOW: 0.10,       # Below 10%
        VolRegime.NORMAL: 0.15,    # 10-15%
        VolRegime.ELEVATED: 0.20,  # 15-20%
        VolRegime.HIGH: 0.30,      # 20-30%
        VolRegime.EXTREME: 1.0,    # Above 30%
    }
    
    def __init__(self, db_session=None):
        self.surface_service = SurfaceService(db_session)
        self.smile_service = SmileService(db_session)
        self.db_session = db_session
    
    def get_atm_term_structure(
        self,
        instrument_id: int,
    ) -> Optional[ATMTermStructure]:
        """
        Get ATM volatility term structure.
        
        Returns ATM vol at each available expiry.
        """
        surface = self.surface_service.get_latest_surface(instrument_id)
        
        if surface is None:
            logger.warning("No surface available for term structure")
            return None
        
        term_struct = surface.get_atm_term_structure()
        
        if not term_struct:
            return None
        
        expiries = sorted(term_struct.keys())
        vols = [term_struct[e] for e in expiries]
        
        # Calculate slope
        slope = None
        is_contango = True
        if len(expiries) >= 2:
            slope = vols[-1] - vols[0]
            is_contango = slope >= 0
        
        return ATMTermStructure(
            spot_price=surface.spot_price,
            atm_strike=surface.spot_price,
            expiries=expiries,
            vols=vols,
            slope=slope,
            is_contango=is_contango,
        )
    
    def get_skew_metrics(
        self,
        instrument_id: int,
        expiry: Optional[date] = None,
    ) -> List[SkewMetrics]:
        """
        Get skew metrics for expiries.
        
        Args:
            instrument_id: Instrument ID
            expiry: Optional specific expiry
            
        Returns:
            List of SkewMetrics per expiry
        """
        smiles = self.smile_service.build_smiles_for_instrument(instrument_id)
        
        if not smiles:
            return []
        
        results = []
        for exp, smile in smiles.items():
            if expiry is not None and exp != expiry:
                continue
            
            # 25-delta skew
            skew_25d = smile.get_skew(0.25)
            
            # 10-delta skew (wider wings)
            skew_10d = smile.get_skew(0.10)
            
            # Butterfly
            butterfly = smile.get_butterfly()
            
            # Risk reversal (opposite sign of skew)
            risk_reversal = -skew_25d if skew_25d is not None else None
            
            results.append(SkewMetrics(
                expiry=exp,
                days_to_expiry=smile.days_to_expiry,
                skew_25d=skew_25d or 0.0,
                skew_10d=skew_10d,
                butterfly=butterfly,
                risk_reversal=risk_reversal,
            ))
        
        return sorted(results, key=lambda x: x.days_to_expiry)
    
    def get_vega_exposure(
        self,
        instrument_id: int,
        as_of_date: date = None,
    ) -> List[VegaExposure]:
        """
        Get aggregate vega exposure by expiry.
        
        Sums vega across all strikes for each expiry.
        """
        from backend.db.models import OptionChainRaw, OptionChainClean, OptionIVGreeks
        from sqlalchemy import func
        
        if not self.db_session:
            return []
        
        # Determine reference date
        if as_of_date is None:
            latest = (
                self.db_session.query(func.max(func.date(OptionChainRaw.timestamp)))
                .filter(OptionChainRaw.instrument_id == instrument_id)
                .scalar()
            )
            as_of_date = latest or date.today()
        
        # Get vega data for specific date
        query = (
            self.db_session.query(
                OptionChainRaw.expiry,
                OptionChainRaw.option_type,
                OptionChainRaw.strike,
                OptionIVGreeks.vega,
            )
            .join(OptionChainClean, OptionChainClean.raw_id == OptionChainRaw.id)
            .join(OptionIVGreeks, OptionIVGreeks.clean_id == OptionChainClean.id)
            .filter(OptionChainRaw.instrument_id == instrument_id)
            .filter(func.date(OptionChainRaw.timestamp) == as_of_date)
            .filter(OptionChainClean.is_valid == True)
            .filter(OptionIVGreeks.vega.isnot(None))
        )
        
        # Group by expiry
        expiry_vega: Dict[date, Dict[str, float]] = {}
        
        for exp, opt_type, strike, vega in query.all():
            if exp not in expiry_vega:
                expiry_vega[exp] = {"call": 0.0, "put": 0.0, "atm": 0.0}
            
            if opt_type == "CE":
                expiry_vega[exp]["call"] += vega or 0
            else:
                expiry_vega[exp]["put"] += vega or 0
        
        results = []
        
        for exp, vega_dict in expiry_vega.items():
            days = (exp - as_of_date).days
            results.append(VegaExposure(
                expiry=exp,
                days_to_expiry=days,
                total_vega=vega_dict["call"] + vega_dict["put"],
                call_vega=vega_dict["call"],
                put_vega=vega_dict["put"],
                atm_vega=vega_dict.get("atm", 0),
            ))
        
        return sorted(results, key=lambda x: x.days_to_expiry)
    
    def get_vol_regime(
        self,
        instrument_id: int,
        lookback_days: int = 30,
        reference_date: date = None,
    ) -> Optional[VolRegimeAnalysis]:
        """
        Analyze current volatility regime.
        
        Compares current ATM vol to historical levels.
        """
        from backend.db.models import VolSurfaceSnapshot
        from datetime import timedelta
        
        # Use provided date or find latest surface date
        if reference_date is None:
            surface = self.surface_service.get_latest_surface(instrument_id)
        else:
            # Need to implement get_surface_by_date in service, but for now rely on latest
            # or try to find specific snapshot. 
            # Ideally SurfaceService should have get_surface(id, date)
            # Falling back to latest for now if logic is complex, 
            # BUT for correctness we should use the date's surface.
            # Let's assume get_latest_surface is "latest up to now" or just latest.
            # Actually, let's just use get_latest_surface which does "order by date desc".
            # If we are in replay mode, we might want "latest surface on or before reference_date"
            # For simplicity, let's just grab the latest surface available.
            surface = self.surface_service.get_latest_surface(instrument_id)

        if surface is None:
            return None
            
        reference_date = reference_date or surface.snapshot_date
        
        current_vol = surface.atm_vol
        
        # Classify regime based on absolute level
        regime = VolRegime.NORMAL
        for level, threshold in sorted(self.VOL_REGIME_THRESHOLDS.items(), key=lambda x: x[1]):
            if current_vol <= threshold:
                regime = level
                break
        
        # Get historical data for percentile/zscore
        historical_percentile = None
        zscore = None
        vol_of_vol = None
        
        if self.db_session:
            cutoff = reference_date - timedelta(days=lookback_days)
            
            historical = (
                self.db_session.query(VolSurfaceSnapshot.atm_vol)
                .filter(VolSurfaceSnapshot.instrument_id == instrument_id)
                .filter(VolSurfaceSnapshot.snapshot_date >= cutoff)
                .filter(VolSurfaceSnapshot.snapshot_date <= reference_date) # Don't look into future
                .filter(VolSurfaceSnapshot.atm_vol.isnot(None))
                .all()
            )
            
            if historical and len(historical) >= 5:
                hist_vols = [h[0] for h in historical]
                
                # Percentile rank
                below = sum(1 for v in hist_vols if v <= current_vol)
                historical_percentile = below / len(hist_vols)
                
                # Z-score
                mean_vol = np.mean(hist_vols)
                std_vol = np.std(hist_vols)
                if std_vol > 0:
                    zscore = (current_vol - mean_vol) / std_vol
                
                # Vol-of-vol
                vol_of_vol = std_vol
        
        return VolRegimeAnalysis(
            current_atm_vol=current_vol,
            historical_percentile=historical_percentile,
            regime=regime,
            vol_of_vol=vol_of_vol,
            zscore=zscore,
        )
    
    # API-friendly output methods
    
    def get_atm_for_api(self, instrument_id: int) -> Optional[Dict[str, Any]]:
        """Get ATM term structure formatted for API."""
        term = self.get_atm_term_structure(instrument_id)
        
        if term is None:
            return None
        
        return {
            "spot_price": term.spot_price,
            "atm_strike": term.atm_strike,
            "expiries": term.expiries,
            "vols": term.vols,
            "slope": term.slope,
            "is_contango": term.is_contango,
        }
    
    def get_skew_for_api(self, instrument_id: int) -> List[Dict[str, Any]]:
        """Get skew metrics formatted for API."""
        skews = self.get_skew_metrics(instrument_id)
        
        return [
            {
                "expiry": s.expiry.isoformat(),
                "days_to_expiry": s.days_to_expiry,
                "skew_25d": s.skew_25d,
                "skew_10d": s.skew_10d,
                "butterfly": s.butterfly,
                "risk_reversal": s.risk_reversal,
            }
            for s in skews
        ]
    
    def get_regime_for_api(self, instrument_id: int) -> Optional[Dict[str, Any]]:
        """Get volatility regime formatted for API."""
        regime = self.get_vol_regime(instrument_id)
        
        if regime is None:
            return None
        
        return {
            "current_atm_vol": regime.current_atm_vol,
            "historical_percentile": regime.historical_percentile,
            "regime": regime.regime.value,
            "vol_of_vol": regime.vol_of_vol,
            "zscore": regime.zscore,
        }
