"""
NSE Option Chain Fetcher.

Fetches NIFTY and BANKNIFTY option chain data from NSE India website.
Handles throttling, retries, and normalizes data structure.
"""

import time
import logging
from datetime import datetime
from typing import Optional, Dict, List, Any
from dataclasses import dataclass

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class OptionRecord:
    """Normalized option record from NSE."""
    symbol: str
    expiry: str  # DD-Mon-YYYY format
    strike: float
    option_type: str  # CE or PE
    last_price: Optional[float]
    bid_price: Optional[float]
    ask_price: Optional[float]
    bid_qty: Optional[int]
    ask_qty: Optional[int]
    volume: Optional[int]
    open_interest: Optional[int]
    change_in_oi: Optional[int]
    underlying_value: float
    timestamp: datetime
    raw_data: Dict[str, Any]


class NSEFetcher:
    """
    Fetches option chain data from NSE India.
    
    Features:
    - Session management with proper headers
    - Automatic retry on throttling
    - Cookie handling for NSE authentication
    - Normalization of CE/PE records
    """
    
    SYMBOLS = {
        "NIFTY": "NIFTY",
        "BANKNIFTY": "BANKNIFTY",
        "NIFTY 50": "NIFTY",
        "NIFTY BANK": "BANKNIFTY",
    }
    
    def __init__(self):
        self.session = self._create_session()
        self._cookies_initialized = False
        
    def _create_session(self) -> requests.Session:
        """Create a session with retry logic."""
        session = requests.Session()
        
        # Configure retries
        retry_strategy = Retry(
            total=settings.nse_retry_attempts,
            backoff_factor=settings.nse_retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        
        # Set headers to mimic browser
        # Note: Valid cookies + correct User-Agent are usually sufficient.
        # Removing specific sec-ch-ua headers to avoid conflicts with iPhone User-Agent.
        session.headers.update({
            "User-Agent": settings.nse_user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://www.nseindia.com/option-chain",
            "Authority": "www.nseindia.com",
            # "Upgrade-Insecure-Requests": "1", # Optional
        })
        
        return session
    
    def _initialize_cookies(self) -> bool:
        """
        Initialize cookies.
        
        Strategy:
        1. Check NSE_COOKIES env var (Manual Bypass)
        2. Visit Homepage -> Option Chain (Automatic)
        """
        # 1. Manual Cookie Injection
        # Use settings (loaded from .env) instead of raw os.getenv
        manual_cookies = settings.nse_cookies
        
        # Debug logging
        if manual_cookies:
            logger.info("Found manual NSE cookies in settings.")
        else:
            logger.warning("No manual NSE cookies found in settings.")

        if manual_cookies:
            try:
                cookie_dict = {}
                for item in manual_cookies.split(";"):
                    if "=" in item:
                        k, v = item.strip().split("=", 1)
                        cookie_dict[k] = v
                
                # Use update to bulk set cookies
                self.session.cookies.update(cookie_dict)
                self._cookies_initialized = True
                logger.info("Successfully injected manual NSE cookies.")
                return True
            except Exception as e:
                logger.error(f"Error parsing manual cookies: {e}")
                # Fallthrough to automatic if parsing fails

        # 2. Automatic Fetching
        try:
            logger.info("Attempting automatic cookie initialization...")
            # Visit main page
            response = self.session.get(
                settings.nse_base_url,
                timeout=settings.nse_request_timeout
            )
            response.raise_for_status()
            
            # Visit option chain page
            self.session.get(
                f"{settings.nse_base_url}/option-chain",
                timeout=settings.nse_request_timeout
            )
            
            self._cookies_initialized = True
            logger.info("NSE cookies initialized automatically")
            return True
            
        except requests.RequestException as e:
            logger.error(f"Failed to initialize NSE cookies: {e}")
            return False
    
    def fetch_option_chain(self, symbol: str = "NIFTY") -> Optional[Dict[str, Any]]:
        """
        Fetch option chain data for given symbol.
        
        Args:
            symbol: NIFTY or BANKNIFTY
            
        Returns:
            Raw JSON response from NSE or None on failure
        """
        # Normalize symbol
        symbol = self.SYMBOLS.get(symbol.upper(), symbol.upper())
        
        # Initialize cookies if needed
        if not self._cookies_initialized:
            if not self._initialize_cookies():
                return None
        
        url = f"{settings.nse_option_chain_url}?symbol={symbol}"
        
        for attempt in range(settings.nse_retry_attempts):
            try:
                logger.info(f"Fetching option chain for {symbol} (attempt {attempt + 1})")
                
                response = self.session.get(
                    url,
                    timeout=settings.nse_request_timeout
                )
                
                # Handle throttling
                if response.status_code == 401:
                    logger.warning("NSE returned 401, reinitializing cookies...")
                    self._cookies_initialized = False
                    if self._initialize_cookies():
                        continue
                    return None
                
                response.raise_for_status()
                data = response.json()
                
                logger.info(f"Successfully fetched {symbol} option chain")
                return data
                
            except requests.exceptions.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                return None
                
            except requests.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < settings.nse_retry_attempts - 1:
                    time.sleep(settings.nse_retry_delay * (attempt + 1))
                continue
        
        logger.error(f"Failed to fetch {symbol} option chain after {settings.nse_retry_attempts} attempts")
        return None
    
    def normalize_option_chain(
        self, 
        raw_data: Dict[str, Any],
        symbol: str
    ) -> List[OptionRecord]:
        """
        Normalize raw NSE option chain data into structured records.
        
        Args:
            raw_data: Raw JSON from NSE API
            symbol: Instrument symbol
            
        Returns:
            List of normalized OptionRecord objects
        """
        records = []
        timestamp = datetime.now()
        
        try:
            # Extract underlying value
            underlying = raw_data.get("records", {}).get("underlyingValue", 0)
            
            # Get option chain data
            option_data = raw_data.get("records", {}).get("data", [])
            
            for item in option_data:
                expiry = item.get("expiryDate", "")
                strike = item.get("strikePrice", 0)
                
                # Process CE (Call) data
                ce_data = item.get("CE", {})
                if ce_data:
                    records.append(OptionRecord(
                        symbol=symbol,
                        expiry=expiry,
                        strike=float(strike),
                        option_type="CE",
                        last_price=ce_data.get("lastPrice"),
                        bid_price=ce_data.get("bidprice"),
                        ask_price=ce_data.get("askPrice"),
                        bid_qty=ce_data.get("bidQty"),
                        ask_qty=ce_data.get("askQty"),
                        volume=ce_data.get("totalTradedVolume"),
                        open_interest=ce_data.get("openInterest"),
                        change_in_oi=ce_data.get("changeinOpenInterest"),
                        underlying_value=float(underlying),
                        timestamp=timestamp,
                        raw_data=ce_data,
                    ))
                
                # Process PE (Put) data
                pe_data = item.get("PE", {})
                if pe_data:
                    records.append(OptionRecord(
                        symbol=symbol,
                        expiry=expiry,
                        strike=float(strike),
                        option_type="PE",
                        last_price=pe_data.get("lastPrice"),
                        bid_price=pe_data.get("bidprice"),
                        ask_price=pe_data.get("askPrice"),
                        bid_qty=pe_data.get("bidQty"),
                        ask_qty=pe_data.get("askQty"),
                        volume=pe_data.get("totalTradedVolume"),
                        open_interest=pe_data.get("openInterest"),
                        change_in_oi=pe_data.get("changeinOpenInterest"),
                        underlying_value=float(underlying),
                        timestamp=timestamp,
                        raw_data=pe_data,
                    ))
            
            logger.info(f"Normalized {len(records)} option records for {symbol}")
            return records
            
        except Exception as e:
            logger.error(f"Error normalizing option chain: {e}")
            return []
    
    def get_expiry_dates(self, raw_data: Dict[str, Any]) -> List[str]:
        """Extract available expiry dates from option chain data."""
        try:
            return raw_data.get("records", {}).get("expiryDates", [])
        except Exception:
            return []
    
    def get_spot_price(self, raw_data: Dict[str, Any]) -> Optional[float]:
        """Extract spot price from option chain data."""
        try:
            return raw_data.get("records", {}).get("underlyingValue")
        except Exception:
            return None


class OptionChainIngestionService:
    """
    Service for ingesting option chain data into database.
    """
    
    def __init__(self, db_session=None):
        self.fetcher = NSEFetcher()
        self.db_session = db_session
    
    def ingest_symbol(self, symbol: str = "NIFTY") -> Dict[str, Any]:
        """
        Fetch and persist option chain data for a symbol.
        
        Args:
            symbol: NIFTY or BANKNIFTY
            
        Returns:
            Summary of ingestion results
        """
        result = {
            "symbol": symbol,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "records_fetched": 0,
            "records_saved": 0,
            "error": None,
        }
        
        # Fetch data
        raw_data = self.fetcher.fetch_option_chain(symbol)
        if not raw_data:
            result["error"] = "Failed to fetch option chain data"
            return result
        
        # Normalize records
        records = self.fetcher.normalize_option_chain(raw_data, symbol)
        result["records_fetched"] = len(records)
        
        if not records:
            result["error"] = "No records found in option chain"
            return result
        
        # Persist to database if session available
        if self.db_session:
            try:
                saved_count = self._save_records(records, raw_data)
                result["records_saved"] = saved_count
            except Exception as e:
                result["error"] = f"Database error: {str(e)}"
                logger.error(f"Failed to save records: {e}")
                return result
        
        result["success"] = True
        return result
    
    def _save_records(self, records: List[OptionRecord], raw_data: Dict) -> int:
        """Save normalized records to database."""
        from backend.db.models import Instrument, OptionChainRaw
        from datetime import datetime
        
        saved = 0
        
        # Get or create instrument
        symbol = records[0].symbol if records else None
        if not symbol:
            return 0
        
        instrument = self.db_session.query(Instrument).filter_by(symbol=symbol).first()
        if not instrument:
            # Create instrument
            lot_size = settings.nifty_lot_size if symbol == "NIFTY" else settings.banknifty_lot_size
            instrument = Instrument(
                symbol=symbol,
                exchange="NSE",
                instrument_type="INDEX",
                lot_size=lot_size,
            )
            self.db_session.add(instrument)
            self.db_session.flush()
        
        # Parse and save records
        for record in records:
            try:
                # Parse expiry date (format: DD-Mon-YYYY)
                expiry_date = datetime.strptime(record.expiry, "%d-%b-%Y").date()
                
                chain_record = OptionChainRaw(
                    instrument_id=instrument.id,
                    timestamp=record.timestamp,
                    expiry=expiry_date,
                    strike=record.strike,
                    option_type=record.option_type,
                    last_price=record.last_price,
                    bid_price=record.bid_price,
                    ask_price=record.ask_price,
                    bid_qty=record.bid_qty,
                    ask_qty=record.ask_qty,
                    volume=record.volume,
                    open_interest=record.open_interest,
                    change_in_oi=record.change_in_oi,
                    spot_price=record.underlying_value,
                    raw_payload=record.raw_data,
                )
                self.db_session.add(chain_record)
                saved += 1
                
            except Exception as e:
                logger.warning(f"Failed to save record: {e}")
                continue
        
        self.db_session.commit()
        logger.info(f"Saved {saved} records to database")
        return saved
    
    def ingest_all(self) -> Dict[str, Any]:
        """Ingest option chains for all configured symbols."""
        results = {}
        for symbol in ["NIFTY", "BANKNIFTY"]:
            results[symbol] = self.ingest_symbol(symbol)
            time.sleep(1)  # Rate limiting between requests
        return results


# Convenience function for standalone usage
def fetch_option_chain(symbol: str = "NIFTY") -> Optional[Dict[str, Any]]:
    """Fetch option chain data without database persistence."""
    fetcher = NSEFetcher()
    return fetcher.fetch_option_chain(symbol)
