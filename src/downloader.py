"""Module for downloading Bible study PDFs from SU101 website."""

import time
import os
import random
from pathlib import Path
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from config import Config


class SU101Downloader:
    """Download daily Bible study materials from SU101."""
    
    def __init__(self):
        """Initialize the downloader."""
        self.config = Config
        self.driver = None
    
    def _setup_driver(self):
        """Set up Chrome webdriver with appropriate options."""
        options = webdriver.ChromeOptions()
        
        # Set download directory
        prefs = {
            "download.default_directory": str(self.config.DOWNLOADS_DIR.absolute()),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": True,
            "profile.default_content_settings.popups": 0
        }
        options.add_experimental_option("prefs", prefs)
        
        # Browser-like settings
        options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.maximize_window()
        
        print(f"  🌐 Chrome webdriver initialized")
    
    def _close_driver(self):
        """Close the webdriver completely."""
        if self.driver:
            self.driver.quit()
            self.driver = None
            print(f"  🔒 Browser closed")
    
    def _get_quarter_from_date(self, date: datetime) -> str:
        """
        Get quarter string from date (q1, q2, q3, q4).
        
        Args:
            date: Date to get quarter for
            
        Returns:
            Quarter string like 'q1'
        """
        quarter = (date.month - 1) // 3 + 1
        return f"q{quarter}"
    
    def download_pdf_for_date(self, date: datetime) -> Path:
        """
        Download PDF for a specific date using Selenium.
        Browser will be closed after each download to reset session.
        
        Args:
            date: Date to download PDF for
            
        Returns:
            Path to downloaded PDF file
            
        Raises:
            Exception: If download fails
        """
        year = date.year
        month = date.strftime("%m")
        day = date.strftime("%d")
        quarter = self._get_quarter_from_date(date)
        
        # Generate filename and path
        filename = f"{year}{month}{day}.pdf"
        filepath = self.config.DOWNLOADS_DIR / filename
        
        # Check if file already exists
        if filepath.exists() and filepath.stat().st_size > 10000:  # > 10KB means likely complete
            print(f"  ✅ File {filename} already exists ({filepath.stat().st_size} bytes)")
            return filepath
        
        # Construct the PDF URL (big5 encoding)
        pdf_url = (
            f"{self.config.SU101_BASE_URL}/su101/{year}{quarter}/big5/"
            f"{month}%E6%9C%88{day}%E6%97%A5.pdf"
        )
        
        print(f"  📄 Attempting download: {filename}")
        print(f"  🔗 URL: {pdf_url}")
        
        try:
            # Setup fresh browser
            self._setup_driver()
            
            # Small delay before navigating
            time.sleep(random.uniform(2, 4))
            
            # Navigate to PDF URL
            self.driver.get(pdf_url)
            
            # Wait for download to complete (check for file)
            max_wait = 30
            wait_interval = 2
            elapsed = 0
            last_size = 0
            stable_count = 0
            
            while elapsed < max_wait:
                time.sleep(wait_interval)
                elapsed += wait_interval
                
                # Check if PDF file exists
                if filepath.exists():
                    file_size = filepath.stat().st_size
                    
                    # If file size is stable and > 10KB, consider it complete
                    if file_size == last_size and file_size > 10000:
                        stable_count += 1
                        if stable_count >= 2:  # Stable for 4 seconds
                            print(f"  ✅ Downloaded successfully: {filename} ({file_size} bytes)")
                            return filepath
                    else:
                        stable_count = 0
                        last_size = file_size
                
                # Check for .crdownload file (download in progress)
                crdownload = self.config.DOWNLOADS_DIR / f"{filename}.crdownload"
                if crdownload.exists():
                    size_mb = crdownload.stat().st_size / (1024 * 1024)
                    print(f"  ⏳ Download in progress... ({size_mb:.1f} MB)")
            
            # Timeout
            raise Exception(f"Download timeout after {max_wait} seconds")
                
        except Exception as e:
            print(f"  ❌ Failed to download {filename}: {str(e)}")
            raise
        finally:
            # Always close browser after each download
            self._close_driver()
    
    def download_date_range(self, start_date: str, end_date: str):
        """
        Download PDFs for a range of dates.
        Downloads one PDF at a time, closes browser, waits 5 minutes, then continues.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        
        total_days = (end - start).days + 1
        print(f"\n{'='*60}")
        print(f"📥 SU101 Downloader - One-at-a-time Mode")
        print(f"{'='*60}")
        print(f"Date range: {start_date} to {end_date}")
        print(f"Total days: {total_days}")
        print(f"Download directory: {self.config.DOWNLOADS_DIR}")
        print(f"\n⚠️  This will take approximately {total_days * 6 / 60:.1f} hours")
        print(f"   (5 min wait between each download)")
        print(f"{'='*60}\n")
        
        # Download each day
        current_date = start
        downloaded_count = 0
        failed_dates = []
        
        while current_date <= end:
            print(f"\n[{downloaded_count + len(failed_dates) + 1}/{total_days}] Processing {current_date.strftime('%Y-%m-%d')}...")
            
            try:
                pdf_path = self.download_pdf_for_date(current_date)
                
                if pdf_path and pdf_path.exists():
                    downloaded_count += 1
                    print(f"  ✅ Success! Total downloaded: {downloaded_count}/{total_days}")
                else:
                    failed_dates.append(current_date.strftime('%Y-%m-%d'))
                    print(f"  ❌ Failed!")
            except Exception as e:
                failed_dates.append(current_date.strftime('%Y-%m-%d'))
                print(f"  ❌ Exception: {str(e)}")
            
            # Move to next day
            current_date += timedelta(days=1)
            
            # 30-second wait between downloads (except after the last one)
            if current_date <= end:
                wait_minutes = 0.5
                wait_seconds = wait_minutes * 60
                print(f"\n  ⏸️  Waiting {wait_minutes} minutes before next download...")
                print(f"  ⏰ Will resume at {(datetime.now() + timedelta(seconds=wait_seconds)).strftime('%H:%M:%S')}")
                time.sleep(wait_seconds)
        
        print(f"\n{'='*60}")
        print(f"📊 Download Summary")
        print(f"{'='*60}")
        print(f"✅ Successfully downloaded: {downloaded_count}/{total_days}")
        
        if failed_dates:
            print(f"❌ Failed downloads: {len(failed_dates)}")
            print("Failed dates:")
            for date in failed_dates:
                print(f"  - {date}")
        
        print(f"\nFiles saved to: {self.config.DOWNLOADS_DIR}")
    
    def close(self):
        """Close the webdriver."""
        self._close_driver()


if __name__ == "__main__":
    Config.validate()
    downloader = SU101Downloader()
    try:
        downloader.download_date_range(
            Config.START_DATE,
            Config.END_DATE
        )
    finally:
        downloader.close()
