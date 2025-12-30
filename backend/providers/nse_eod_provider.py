
from typing import List, Dict, Any, Optional
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.providers.base import MarketDataProvider
from backend.db.models import OptionChainRaw, Instrument

class NSEEODProvider(MarketDataProvider):
    """
    Market data provider using local NSE EOD database.
    """
    
    def __init__(self, db_session: Session):
        self.db = db_session
        
    def get_option_chain(self, symbol: str, expiry: date) -> List[Dict[str, Any]]:
        """
        Fetch option chain from DB.
        """
        # Find instrument
        instrument = self.db.query(Instrument).filter_by(symbol=symbol).first()
        if not instrument:
            return []
            
        # Query raw options
        records = (
            self.db.query(OptionChainRaw)
            .filter(
                OptionChainRaw.instrument_id == instrument.id,
                OptionChainRaw.expiry == expiry
            )
            .all()
        )
        
        # Convert to list of dicts
        result = []
        for r in records:
            result.append({
                "strike": r.strike,
                "option_type": r.option_type,
                "last_price": r.last_price,
                "volume": r.volume,
                "open_interest": r.open_interest,
                "expiry": r.expiry
            })
            
        return result

    def get_spot_price(self, symbol: str) -> Optional[float]:
        """
        Get latest spot price available in DB (from most recent option chain).
        """
        # This is tricky for EOD. We might need a specific date.
        # If no date provided, maybe return None or latest known?
        # The interface doesn't specify date for spot price, implies "current" (which for EOD is latest).
        
        instrument = self.db.query(Instrument).filter_by(symbol=symbol).first()
        if not instrument:
            return None
            
        last_record = (
            self.db.query(OptionChainRaw)
            .filter(OptionChainRaw.instrument_id == instrument.id)
            .order_by(OptionChainRaw.timestamp.desc())
            .first()
        )
        
        return last_record.spot_price if last_record else None

    def get_expiries(self, symbol: str) -> List[date]:
        """
        Get all available expiries for a symbol.
        """
        instrument = self.db.query(Instrument).filter_by(symbol=symbol).first()
        if not instrument:
            return []
            
        expiries = (
            self.db.query(OptionChainRaw.expiry)
            .filter(OptionChainRaw.instrument_id == instrument.id)
            .distinct()
            .order_by(OptionChainRaw.expiry)
            .all()
        )
        
        return [e[0] for e in expiries]
    
    def subscribe(self, symbol: str) -> bool:
        # EOD provider does not support live subscription
        return False
