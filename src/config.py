"""Configuration management for Bible Study Translation."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Application configuration."""
    
    # SU101 Website
    SU101_USERNAME = os.getenv("SU101_USERNAME")
    SU101_PASSWORD = os.getenv("SU101_PASSWORD")
    SU101_BASE_URL = "https://www.su101.net"
    
    # Translation APIs
    BABELDOC_API_KEY = os.getenv("BABELDOC_API_KEY")
    BABELDOC_API_URL = os.getenv("BABELDOC_API_URL", "https://api.babeldoc.ai")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    
    # Date range
    START_DATE = os.getenv("START_DATE", "2026-01-01")
    END_DATE = os.getenv("END_DATE", "2026-03-31")
    
    # Paths
    BASE_DIR = Path(__file__).parent.parent
    DOWNLOADS_DIR = BASE_DIR / "downloads"
    OUTPUT_DIR = BASE_DIR / "output"
    TRANSLATED_DIR = BASE_DIR / "translated"
    
    # Ensure directories exist
    DOWNLOADS_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    TRANSLATED_DIR.mkdir(exist_ok=True)
    
    @classmethod
    def validate(cls):
        """Validate that required configuration is present."""
        missing = []
        
        if not cls.SU101_USERNAME:
            missing.append("SU101_USERNAME")
        if not cls.SU101_PASSWORD:
            missing.append("SU101_PASSWORD")
        if not cls.BABELDOC_API_KEY and not cls.GEMINI_API_KEY:
            missing.append("BABELDOC_API_KEY or GEMINI_API_KEY (at least one required)")
        
        if missing:
            raise ValueError(
                f"Missing required configuration: {', '.join(missing)}\n"
                "Please create a .env file with your credentials."
            )
