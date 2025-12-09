
import logging
import pandas as pd
from sqlalchemy.orm import Session
from datetime import datetime

from backend.db.models import Instrument, OptionChainRaw
from backend.config.settings import settings

logger = logging.getLogger(__name__)

class DBIngestionService:
    """
    Service to ingest normalized dataframes into the database.
    """
    
    def __init__(self, db_session: Session):
        self.db = db_session
        
    def ingest_dataframe(self, df: pd.DataFrame) -> int:
        """
        Ingests a normalized dataframe into option_chain_raw.
        
        Args:
            df: Normalized pandas DataFrame.
            
        Returns:
            Number of records inserted.
        """
        if df is None or df.empty:
            return 0
            
        count = 0
        
        # Cache instruments to minimize DB queries
        instruments = {}
        
        # Get unique symbols
        symbols = df['symbol'].unique()
        
        for symbol in symbols:
            # Check if instrument exists
            inst = self.db.query(Instrument).filter_by(symbol=symbol).first()
            if not inst:
                # Create default instrument
                # Try to guess lot size or default to 0 (user can update later)
                # Settings only has NIFTY/BANKNIFTY
                lot_size = 0
                if symbol == "NIFTY":
                    lot_size = settings.nifty_lot_size
                elif symbol == "BANKNIFTY":
                    lot_size = settings.banknifty_lot_size
                
                inst = Instrument(
                    symbol=symbol,
                    lot_size=lot_size,
                    exchange="NSE",
                    instrument_type="INDEX" # Assumption for now
                )
                self.db.add(inst)
                self.db.flush() # Get ID
                logger.info(f"Created new instrument: {symbol}")
            
            instruments[symbol] = inst.id
            
        # Bulk insert is faster, but we need to map instrument_id
        # Let's do it row by row for safety or use bulk_insert_mappings
        
        records_to_insert = []
        
        for _, row in df.iterrows():
            try:
                inst_id = instruments.get(row['symbol'])
                
                # Spot price might be 0 if not found from normalizer
                # If 0, we might want to flag it or handle it. 
                # Model says spot_price nullable=False. So 0.0 is fine for now but analytics will fail.
                
                record = {
                    "instrument_id": inst_id,
                    "timestamp": row['trade_date'], # Note: trade_date matches timestamp in model? Model timestamp is DateTime. trade_date is date.
                    # We should probably convert valid date to datetime or check model definition.
                    # Model: timestamp: Mapped[datetime]
                    # Data: trade_date is date object (from normalizer)
                    
                    "expiry": row['expiry'],
                    "strike": row['strike'],
                    "option_type": row['option_type'],
                    "last_price": row['last_price'] if pd.notnull(row['last_price']) else None,
                    "bid_price": None, # EOD doesn't have bid/ask usually
                    "ask_price": None,
                    "volume": int(row['volume']),
                    "open_interest": int(row['open_interest']),
                    "spot_price": row['spot_price'] if pd.notnull(row['spot_price']) else 0.0,
                    "created_at": datetime.utcnow()
                }
                
                # Convert date to datetime (midnight)
                if hasattr(record['timestamp'], 'strftime'):
                     # if it's already date/datetime
                     record['timestamp'] = datetime.combine(record['timestamp'], datetime.min.time())

                records_to_insert.append(record)
                
            except Exception as e:
                logger.warning(f"Skipping row due to error: {e}")
                continue
                
        if records_to_insert:
            try:
                self.db.bulk_insert_mappings(OptionChainRaw, records_to_insert)
                self.db.commit()
                count = len(records_to_insert)
                logger.info(f"Successfully inserted {count} records into OptionChainRaw")
            except Exception as e:
                self.db.rollback()
                logger.error(f"Bulk insert failed: {e}")
                
        return count
