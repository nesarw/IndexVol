"""
Volatility Surface Modeling.

Constructs 3D volatility surfaces σ(K, T) using interpolation.
"""

import logging
from datetime import date, datetime
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import RectBivariateSpline, griddata

from backend.config.settings import settings
from .smile import SmileService, VolatilitySmile

logger = logging.getLogger(__name__)


@dataclass
class VolatilitySurface:
    """3D volatility surface."""
    instrument_id: int
    snapshot_date: date
    snapshot_time: datetime
    spot_price: float
    
    # Grid data
    strikes: np.ndarray  # 1D array of strikes
    expiries: np.ndarray  # 1D array of days to expiry
    iv_matrix: np.ndarray  # 2D matrix [expiry_idx, strike_idx]
    
    # Interpolator
    interpolator: Optional[RectBivariateSpline] = None
    
    # Summary metrics
    atm_vol: float = 0.0
    skew_25d: Optional[float] = None
    term_slope: Optional[float] = None
    
    def get_iv(self, strike: float, days_to_expiry: float) -> Optional[float]:
        """
        Get interpolated IV for strike and time to expiry.
        
        Args:
            strike: Strike price
            days_to_expiry: Days to expiry
            
        Returns:
            Interpolated IV or None
        """
        if self.interpolator is None:
            return None
        
        # Clamp to valid range
        strike = max(self.strikes.min(), min(self.strikes.max(), strike))
        dte = max(self.expiries.min(), min(self.expiries.max(), days_to_expiry))
        
        try:
            val = self.interpolator(dte, strike, grid=False)
            iv = val.item() if hasattr(val, 'item') else val[0]
            return float(max(0.01, iv))  # Floor at 1% vol
        except Exception as e:
            logger.warning(f"Interpolation error: {e}")
            return None
    
    def get_atm_term_structure(self, atm_strike: float = None) -> Dict[int, float]:
        """Get ATM volatility at each expiry."""
        atm = atm_strike or self.spot_price
        
        result = {}
        for dte in self.expiries:
            iv = self.get_iv(atm, dte)
            if iv is not None:
                result[int(dte)] = iv
        
        return result
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert surface to dictionary for storage."""
        return {
            "strikes": self.strikes.tolist(),
            "expiries": self.expiries.tolist(),
            "iv_matrix": self.iv_matrix.tolist(),
            "atm_vol": self.atm_vol,
            "skew_25d": self.skew_25d,
            "term_slope": self.term_slope,
            "spot_price": self.spot_price,
            "snapshot_date": self.snapshot_date.isoformat(),
            "snapshot_time": self.snapshot_time.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], instrument_id: int) -> "VolatilitySurface":
        """Reconstruct surface from dictionary."""
        strikes = np.array(data["strikes"])
        expiries = np.array(data["expiries"])
        iv_matrix = np.array(data["iv_matrix"])
        
        # Parse dates if available
        snap_date = date.today()
        if "snapshot_date" in data:
            try:
                snap_date = date.fromisoformat(data["snapshot_date"])
            except:
                pass
                
        snap_time = datetime.now()
        if "snapshot_time" in data:
            try:
                snap_time = datetime.fromisoformat(data["snapshot_time"])
            except:
                pass
        
        surface = cls(
            instrument_id=instrument_id,
            snapshot_date=snap_date,
            snapshot_time=snap_time,
            spot_price=data.get("spot_price", 0),
            strikes=strikes,
            expiries=expiries,
            iv_matrix=iv_matrix,
            atm_vol=data.get("atm_vol", 0),
            skew_25d=data.get("skew_25d"),
            term_slope=data.get("term_slope"),
        )
        
        # Rebuild interpolator
        try:
            surface.interpolator = RectBivariateSpline(
                expiries, strikes, iv_matrix, kx=min(3, len(expiries)-1), ky=min(3, len(strikes)-1)
            )
        except Exception as e:
            logger.warning(f"Could not rebuild interpolator: {e}")
        
        return surface


class SurfaceBuilder:
    """
    Builds 3D volatility surfaces from smile data.
    
    Features:
    - Combines multiple expiry smiles
    - Bivariate spline interpolation
    - Grid regularization
    - Edge extrapolation
    """
    
    def __init__(
        self,
        strike_grid_points: int = 50,
        min_expiries: int = 2,
    ):
        """
        Initialize surface builder.
        
        Args:
            strike_grid_points: Number of points in strike grid
            min_expiries: Minimum expiries for surface construction
        """
        self.strike_grid_points = strike_grid_points
        self.min_expiries = min_expiries
    
    def build_surface(
        self,
        smiles: Dict[date, VolatilitySmile],
        instrument_id: int,
        spot_price: float,
    ) -> Optional[VolatilitySurface]:
        """
        Build volatility surface from individual smiles.
        
        Args:
            smiles: Dictionary of expiry -> VolatilitySmile
            instrument_id: Instrument ID
            spot_price: Current spot price
            
        Returns:
            VolatilitySurface or None
        """
        if len(smiles) < self.min_expiries:
            logger.warning(f"Need at least {self.min_expiries} expiries, got {len(smiles)}")
            return None
        
        # Sort by days to expiry
        sorted_smiles = sorted(smiles.items(), key=lambda x: x[1].days_to_expiry)
        
        # Get common strike range
        all_strikes = []
        for exp, smile in sorted_smiles:
            all_strikes.extend(smile.strikes.tolist())
        
        min_strike = max(spot_price * 0.7, min(all_strikes))
        max_strike = min(spot_price * 1.3, max(all_strikes))
        
        # Create regular strike grid
        strikes = np.linspace(min_strike, max_strike, self.strike_grid_points)
        expiries = np.array([smile.days_to_expiry for exp, smile in sorted_smiles])
        
        # Build IV matrix
        iv_matrix = np.zeros((len(expiries), len(strikes)))
        
        for i, (exp, smile) in enumerate(sorted_smiles):
            for j, k in enumerate(strikes):
                iv = smile.get_iv(k)
                if iv is not None:
                    iv_matrix[i, j] = iv
                else:
                    # Simple extrapolation using endpoints
                    if k < smile.strikes.min():
                        iv_matrix[i, j] = smile.ivs[0]
                    else:
                        iv_matrix[i, j] = smile.ivs[-1]
        
        # Build bivariate spline interpolator
        interpolator = None
        try:
            kx = min(3, len(expiries) - 1)
            ky = min(3, len(strikes) - 1)
            interpolator = RectBivariateSpline(expiries, strikes, iv_matrix, kx=kx, ky=ky)
        except Exception as e:
            logger.error(f"Failed to build surface interpolator: {e}")
            return None
        
        # Wrapper to safely call interpolator
        def get_interp_val(x, y):
            try:
                # RectBivariateSpline(grid=False) returns array
                # Use .item() to handle 0-d or 1-d size-1
                val = interpolator(x, y, grid=False)
                return val.item() if hasattr(val, 'item') else val[0]
            except:
                return 0.0

        # Calculate summary metrics
        atm_vol = 0.0
        if len(expiries) > 0:
            atm_vol = float(get_interp_val(expiries[0], spot_price))
        
        # Skew at 25% OTM
        skew_25d = None
        try:
            put_strike = spot_price * 0.75
            call_strike = spot_price * 1.25
            front_expiry = expiries[0]
            
            put_iv = float(get_interp_val(front_expiry, put_strike))
            call_iv = float(get_interp_val(front_expiry, call_strike))
            skew_25d = put_iv - call_iv
        except Exception:
            pass
        
        # Term slope (back - front ATM vol)
        term_slope = None
        if len(expiries) >= 2:
            try:
                front_vol = float(get_interp_val(expiries[0], spot_price))
                back_vol = float(get_interp_val(expiries[-1], spot_price))
                term_slope = back_vol - front_vol
            except Exception:
                pass
        
        return VolatilitySurface(
            instrument_id=instrument_id,
            snapshot_date=date.today(),
            snapshot_time=datetime.now(),
            spot_price=spot_price,
            strikes=strikes,
            expiries=expiries,
            iv_matrix=iv_matrix,
            interpolator=interpolator,
            atm_vol=atm_vol,
            skew_25d=skew_25d,
            term_slope=term_slope,
        )


class SurfaceService:
    """
    Service for building and persisting volatility surfaces.
    """
    
    def __init__(self, db_session=None):
        self.smile_service = SmileService(db_session)
        self.builder = SurfaceBuilder()
        self.db_session = db_session
    
    def build_and_store_surface(
        self,
        instrument_id: int,
        as_of_date: date = None,
    ) -> Optional[VolatilitySurface]:
        """
        Build and persist volatility surface.
        
        Args:
            instrument_id: Instrument ID
            as_of_date: Date for data
            
        Returns:
            VolatilitySurface or None
        """
        from backend.db.models import Instrument, VolSurfaceSnapshot
        
        as_of_date = as_of_date or date.today()
        
        # Get instrument for spot price
        if self.db_session:
            inst = self.db_session.query(Instrument).get(instrument_id)
            if not inst:
                logger.error(f"Instrument {instrument_id} not found")
                return None
        
        # Build smiles
        smiles = self.smile_service.build_smiles_for_instrument(instrument_id, as_of_date)
        
        if not smiles:
            logger.warning("No smiles available for surface construction")
            return None
        
        # Get spot price from first smile
        spot_price = list(smiles.values())[0].spot_price
        
        # Build surface
        surface = self.builder.build_surface(smiles, instrument_id, spot_price)
        
        if surface is None:
            return None
        
        # Store snapshot
        if self.db_session:
            snapshot = VolSurfaceSnapshot(
                instrument_id=instrument_id,
                snapshot_date=as_of_date,
                snapshot_time=datetime.now(),
                surface_method="CUBIC_SPLINE",
                surface_data=surface.to_dict(),
                atm_vol=surface.atm_vol,
                skew_25d=surface.skew_25d,
                term_slope=surface.term_slope,
            )
            self.db_session.add(snapshot)
            self.db_session.commit()
            logger.info(f"Stored surface snapshot for instrument {instrument_id}")
        
        return surface
    
    def get_latest_surface(self, instrument_id: int) -> Optional[VolatilitySurface]:
        """Get most recent surface from database."""
        from backend.db.models import VolSurfaceSnapshot
        
        if not self.db_session:
            return None
        
        snapshot = (
            self.db_session.query(VolSurfaceSnapshot)
            .filter(VolSurfaceSnapshot.instrument_id == instrument_id)
            .order_by(VolSurfaceSnapshot.snapshot_date.desc(), VolSurfaceSnapshot.snapshot_time.desc())
            .first()
        )
        
        if not snapshot:
            return None
        
        return VolatilitySurface.from_dict(snapshot.surface_data, instrument_id)
    
    def get_surface_for_api(self, instrument_id: int) -> Optional[Dict[str, Any]]:
        """
        Get surface data formatted for API/frontend.
        
        Returns surface grid and metadata for 3D visualization.
        """
        surface = self.get_latest_surface(instrument_id)
        
        if surface is None:
            # Try building fresh
            surface = self.build_and_store_surface(instrument_id)
        
        if surface is None:
            return None
        
        return {
            "instrument_id": instrument_id,
            "snapshot_date": surface.snapshot_date.isoformat(),
            "spot_price": surface.spot_price,
            "atm_vol": surface.atm_vol,
            "skew_25d": surface.skew_25d,
            "term_slope": surface.term_slope,
            "strikes": surface.strikes.tolist(),
            "expiries": surface.expiries.tolist(),  # days to expiry
            "iv_matrix": surface.iv_matrix.tolist(),  # [expiry_idx][strike_idx]
        }
