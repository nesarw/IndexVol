
import zipfile
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

class Unzipper:
    """
    Handles unzipping of NSE Bhavcopy files.
    """
    
    def __init__(self, extract_dir: str = "data/extracted"):
        self.extract_dir = Path(extract_dir)
        self.extract_dir.mkdir(parents=True, exist_ok=True)

    def unzip_file(self, zip_path: Path) -> Optional[Path]:
        """
        Unzips a file to the extract directory.
        
        Args:
            zip_path: Path to the zip file.
            
        Returns:
            Path to the extracted CSV file (assuming there's one main CSV).
            Returns None if extraction fails or no CSV is found.
        """
        if not zip_path or not zip_path.exists():
            logger.error(f"Zip file not found: {zip_path}")
            return None
            
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # List files in zip to find the CSV
                file_list = zip_ref.namelist()
                csv_files = [f for f in file_list if f.lower().endswith('.csv')]
                
                if not csv_files:
                    logger.warning(f"No CSV file found inside {zip_path.name}")
                    return None
                
                # We expect the bhavcopy zip to contain one main CSV
                target_file = csv_files[0]
                zip_ref.extract(target_file, self.extract_dir)
                
                extracted_path = self.extract_dir / target_file
                logger.info(f"Extracted {extracted_path}")
                return extracted_path
                
        except zipfile.BadZipFile:
            logger.error(f"Bad zip file: {zip_path}")
            return None
        except Exception as e:
            logger.error(f"Error unzipping {zip_path}: {e}")
            return None
