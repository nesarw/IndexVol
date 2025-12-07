
import os
import logging
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

class NSEDownloader:
    """
    Downloads official NSE EOD derivatives files (Bhavcopy).
    """

    BASE_URL = "https://archives.nseindia.com/content/historical/DERIVATIVES"
    
    def __init__(self, download_dir: str = "data/raw"):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Set up a session with headers to mimic a browser
        self.session = requests.Session()
        self.session.headers.update({
             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
             "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
             "Referer": "https://www.nseindia.com/",
             "Host": "archives.nseindia.com"
        })

    def download_bhavcopy(self, date: datetime) -> Optional[Path]:
        """
        Downloads the FO Bhavcopy for a specific date.
        
        Args:
            date: The date to download data for.
            
        Returns:
            Path to the downloaded file if successful, None otherwise.
        """
        # Format: {YYYY}/{MMM}/fo{DD}{MMM}{YYYY}bhav.csv.zip
        year = date.strftime("%Y")
        mon = date.strftime("%b").upper()
        dd = date.strftime("%d")
        
        filename = f"fo{dd}{mon}{year}bhav.csv.zip"
        url = f"{self.BASE_URL}/{year}/{mon}/{filename}"
        
        target_path = self.download_dir / filename
        
        if target_path.exists():
            logger.info(f"File already exists: {target_path}")
            return target_path
            
        try:
            logger.info(f"Downloading {url}...")
            response = self.session.get(url, stream=True, timeout=30)
            
            if response.status_code == 200:
                with open(target_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                logger.info(f"Downloaded to {target_path}")
                return target_path
            elif response.status_code == 404:
                logger.warning(f"File not found (404) for date {date.date()} - likely a holiday or weekend.")
                return None
            else:
                logger.error(f"Failed to download. Status code: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error downloading bhavcopy for {date.date()}: {e}")
            return None
