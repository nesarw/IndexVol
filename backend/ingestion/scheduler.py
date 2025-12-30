
import logging
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from backend.ingestion.nse_downloader import NSEDownloader
from backend.ingestion.unzipper import Unzipper
from backend.ingestion.normalizer import Normalizer
from backend.ingestion.validators import Validator
from backend.db.session import get_db_context
from backend.ingestion.db_ingestion import DBIngestionService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class IngestionPipeline:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.downloader = NSEDownloader(download_dir=self.data_dir / "raw")
        self.unzipper = Unzipper(extract_dir=self.data_dir / "extracted")
        self.normalizer = Normalizer()
        self.validator = Validator()

    def run_for_date(self, date: datetime) -> bool:
        """
        Runs the full ingestion pipeline for a specific date.
        
        Steps:
        1. Download Zip
        2. Unzip
        3. Normalize
        4. Validate
        5. Store (CSV + DB)
        """
        logger.info(f"Starting pipeline for {date.date()}")
        
        # 1. Download
        zip_path = self.downloader.download_bhavcopy(date)
        if not zip_path:
            logger.error("Download failed or file not available.")
            return False
            
        # 2. Unzip
        csv_path = self.unzipper.unzip_file(zip_path)
        if not csv_path:
            logger.error("Unzip failed.")
            return False
            
        # 3. Normalize
        df = self.normalizer.normalize_file(csv_path)
        if df is None:
            logger.error("Normalization failed.")
            return False
            
        # 4. Validate
        is_valid, msg = self.validator.validate_dataframe(df)
        if not is_valid:
            logger.error(f"Validation failed: {msg}")
            return False
            
        # 5. Store to CSV (Backup/Debug)
        clean_dir = self.data_dir / "clean"
        clean_dir.mkdir(parents=True, exist_ok=True)
        clean_path = clean_dir / f"clean_fo_{date.strftime('%Y%b%d')}.csv"
        df.to_csv(clean_path, index=False)
        logger.info(f"Clean data saved to {clean_path}")
        
        # 6. Store to DB
        try:
            with get_db_context() as db:
                service = DBIngestionService(db)
                count = service.ingest_dataframe(df)
                logger.info(f"DB Ingestion complete: {count} records.")
        except Exception as e:
            logger.error(f"DB Ingestion failed (check database connection): {e}")
            # We don't return False here because CSV was successful, so "ingestion" to disk worked.
            # But maybe we should warn usage.
        
        return True

def main():
    parser = argparse.ArgumentParser(description="NSE EOD Data Ingestion Pipeline")
    parser.add_argument("--date", type=str, help="Date in YYYY-MM-DD format", required=False)
    parser.add_argument("--days", type=int, default=1, help="Number of past days to check if date not provided")
    
    args = parser.parse_args()
    
    pipeline = IngestionPipeline()
    
    if args.date:
        try:
            date = datetime.strptime(args.date, "%Y-%m-%d")
            pipeline.run_for_date(date)
        except ValueError:
            logger.error("Invalid date format. Use YYYY-MM-DD")
    else:
        # Default to today - 1 (since EOD comes in evening/next day)
        # Or a loop for last N days
        for i in range(args.days):
            date = datetime.now() - timedelta(days=i)
            # Skip weekends if simple check wanted, but downloader handles 404
            pipeline.run_for_date(date)

if __name__ == "__main__":
    main()
