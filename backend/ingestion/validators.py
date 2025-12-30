
import pandas as pd
import logging
from typing import Tuple

logger = logging.getLogger(__name__)

class Validator:
    """
    Validates normalized option data.
    """
    
    @staticmethod
    def validate_dataframe(df: pd.DataFrame) -> Tuple[bool, str]:
        """
        Performs sanity checks on the dataframe.
        
        Args:
            df: Normalized pandas DataFrame.
            
        Returns:
            Tuple (is_valid, error_message)
        """
        if df is None or df.empty:
            return False, "DataFrame is empty or None"
            
        # Check for missing values in critical columns
        critical_cols = ['symbol', 'expiry', 'strike', 'option_type', 'settlement_price']
        for col in critical_cols:
            if col not in df.columns:
                 return False, f"Missing critical column: {col}"
            if df[col].isnull().any():
                 return False, f"Null values found in column: {col}"
                 
        # specific sanity checks
        if (df['strike'] <= 0).any():
            return False, "Found non-positive strike prices"
            
        if (df['settlement_price'] < 0).any():
            return False, "Found negative settlement prices"
            
        if not df['option_type'].isin(['CE', 'PE']).all():
            return False, "Invalid option types found (must be CE or PE)"

        logger.info("Validation passed.")
        return True, "Success"
