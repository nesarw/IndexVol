
import pandas as pd
import logging
from pathlib import Path
from typing import List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class Normalizer:
    """
    Normalizes raw NSE Bhavcopy CSV data into a clean structure.
    """

    # NSE CSV Columns Mapping
    COL_MAPPING = {
        'SYMBOL': 'symbol',
        'EXPIRY_DT': 'expiry',
        'STRIKE_PR': 'strike',
        'OPTION_TYP': 'option_type',
        'SETTLE_PR': 'settlement_price',
        'CLOSE': 'last_price',
        'OPEN_INT': 'open_interest',
        'CONTRACTS': 'volume',
        'TIMESTAMP': 'trade_date',
        'INSTRUMENT': 'instrument'
    }

    def normalize_file(self, csv_path: Path) -> Optional[pd.DataFrame]:
        """
        Reads and normalizes a Bhavcopy CSV file.
        Derives 'spot_price' from the underlying Futures (FUTIDX/FUTSTK) if available.
        """
        if not csv_path or not csv_path.exists():
            logger.error(f"CSV file not found: {csv_path}")
            return None
            
        try:
            df = pd.read_csv(csv_path)
            
            # Standardize column names
            df.columns = [c.strip().upper() for c in df.columns]
            
            # --- DERIVE SPOT PRICE FROM FUTURES ---
            # Group by Symbol to find the nearest Future price
            futures_df = df[df['INSTRUMENT'].isin(['FUTIDX', 'FUTSTK'])].copy()
            
            # Parse expiry for sorting
            futures_df['EXPIRY_DT'] = pd.to_datetime(futures_df['EXPIRY_DT'], format='%d-%b-%Y')
            
            # Sort by Symbol and Expiry (Ascending) to get nearest expiry first
            futures_df = futures_df.sort_values(by=['SYMBOL', 'EXPIRY_DT'])
            
            # Drop duplicates to keep only the nearest expiry future for each symbol
            nearest_futures = futures_df.drop_duplicates(subset=['SYMBOL'], keep='first')
            
            # Create a map: Symbol -> Close Price (Spot Proxy)
            spot_map = nearest_futures.set_index('SYMBOL')['CLOSE'].to_dict()
            
            # --- PROCESS OPTIONS ---
            # Filter for Options only (OPTIDX, OPTSTK)
            df = df[df['INSTRUMENT'].isin(['OPTIDX', 'OPTSTK'])].copy()
            
            if df.empty:
                logger.warning(f"No option data found in {csv_path}")
                return None

            # Rename columns
            df.rename(columns=self.COL_MAPPING, inplace=True)
            
            # Map Spot Price
            df['spot_price'] = df['symbol'].map(spot_map)
            df['spot_price'] = df['spot_price'].fillna(0.0)
            
            # Keep only necessary columns
            required_cols = [
                'symbol', 'expiry', 'strike', 'option_type', 
                'settlement_price', 'last_price', 'open_interest', 'volume', 'trade_date', 'spot_price'
            ]
            
            # Ensure all required columns exist
            existing_cols = [c for c in required_cols if c in df.columns]
            df = df[existing_cols]
            
            # Data cleaning/formatting
            
            # Parse dates
            # NSE timestamps are usually like "29-DEC-2023"
            df['expiry'] = pd.to_datetime(df['expiry'], format='%d-%b-%Y').dt.date
            df['trade_date'] = pd.to_datetime(df['trade_date'], format='%d-%b-%Y').dt.date
            
            # Ensure proper types
            df['strike'] = pd.to_numeric(df['strike'], errors='coerce')
            df['settlement_price'] = pd.to_numeric(df['settlement_price'], errors='coerce')
            df['last_price'] = pd.to_numeric(df['last_price'], errors='coerce')
            df['spot_price'] = pd.to_numeric(df['spot_price'], errors='coerce')
            df['open_interest'] = pd.to_numeric(df['open_interest'], errors='coerce').fillna(0).astype(int)
            df['volume'] = pd.to_numeric(df['volume'], errors='coerce').fillna(0).astype(int)
            
            logger.info(f"Normalized {len(df)} records from {csv_path.name}")
            return df
            
        except Exception as e:
            logger.error(f"Error normalizing {csv_path}: {e}")
            return None
