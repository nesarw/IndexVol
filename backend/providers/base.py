
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import date

class MarketDataProvider(ABC):
    """
    Abstract interface for market data providers.
    This ensures the system is provider-agnostic.
    """

    @abstractmethod
    def get_option_chain(self, symbol: str, expiry: date) -> List[Dict[str, Any]]:
        """
        Fetch option chain for a given symbol and expiry.
        Returns a list of option records (dictionaries).
        """
        pass

    @abstractmethod
    def get_spot_price(self, symbol: str) -> Optional[float]:
        """
        Fetch current spot price for the symbol.
        """
        pass

    @abstractmethod
    def get_expiries(self, symbol: str) -> List[date]:
        """
        Get available expiry dates for a symbol.
        """
        pass
    
    @abstractmethod
    def subscribe(self, symbol: str) -> bool:
        """
        Subscribe to live updates for a symbol (for WebSocket implementation).
        """
        pass
