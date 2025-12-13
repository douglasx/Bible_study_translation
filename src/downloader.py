"""Module for downloading Bible study PDFs from SU101 website."""

import time
import os
from pathlib import Path
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from config import Config


class SU101Downloader:
    """Download daily Bible study materials from SU101."""
    
    def __init__(self):
        """Initialize the downloader with Chrome webdriver."""
        self.config = Config
        self.driver = None
        self._setup_driver()
    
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
        
        # Keep browser visible for debugging
        # options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.maximize_window()
        print(f"Chrome webdriver initialized")
        print(f"Download directory: {self.config.DOWNLOADS_DIR.absolute()}")
    
    def login(self):
        """Login to SU101 website."""
        try:
            print("Navigating to SU101 login page...")
            self.driver.get(f"{self.config.SU101_BASE_URL}")
            time.sleep(2)
            
            wait = WebDriverWait(self.driver, 15)
            
            # Try different login field selectors
            print("Looking for login form...")
            username_field = None
            password_field = None
            
            # Try common field name/id patterns
            username_selectors = [
                (By.ID, "username"),
                (By.ID, "user"),
                (By.NAME, "username"),
                (By.NAME, "user"),
                (By.CSS_SELECTOR, "input[type='text']"),
                (By.CSS_SELECTOR, "input[type='email']"),
            ]
            
            for by, selector in username_selectors:
                try:
                    username_field = wait.until(EC.presence_of_element_located((by, selector)))
                    print(f"✓ Found username field with {by}: {selector}")
                    break
                except TimeoutException:
                    continue
            
            if not username_field:
                print("❌ Could not find username field. Please inspect the page manually.")
                input("Press Enter after logging in manually in the browser...")
                return
            
            # Find password field
            password_selectors = [
                (By.ID, "password"),
                (By.ID, "pass"),
                (By.NAME, "password"),
                (By.NAME, "pass"),
                (By.CSS_SELECTOR, "input[type='password']"),
            ]
            
            for by, selector in password_selectors:
                try:
                    password_field = self.driver.find_element(by, selector)
                    print(f"✓ Found password field with {by}: {selector}")
                    break
                except NoSuchElementException:
                    continue
            
            if not password_field:
                print("❌ Could not find password field")
                input("Press Enter after logging in manually...")
                return
            
            # Fill in credentials
            print("Entering credentials...")
            username_field.clear()
            username_field.send_keys(self.config.SU101_USERNAME)
            time.sleep(0.5)
            
            password_field.clear()
            password_field.send_keys(self.config.SU101_PASSWORD)
            time.sleep(0.5)
            
            # Try to find and click login button
            print("Looking for login button...")
            login_button = None
            button_selectors = [
                (By.CSS_SELECTOR, "button[type='submit']"),
                (By.CSS_SELECTOR, "input[type='submit']"),
                (By.XPATH, "//button[contains(text(), 'Login')]"),
                (By.XPATH, "//button[contains(text(), 'Sign in')]"),
                (By.XPATH, "//input[@value='Login']"),
            ]
            
            for by, selector in button_selectors:
                try:
                    login_button = self.driver.find_element(by, selector)
                    print(f"✓ Found login button with {by}: {selector}")
                    break
                except NoSuchElementException:
                    continue
            
            if login_button:
                login_button.click()
            else:
                # Try submitting with Enter key
                print("Trying to submit with Enter key...")
                password_field.send_keys(Keys.RETURN)
            
            # Wait for login to complete
            time.sleep(3)
            print("✅ Login attempt completed")
            print(f"Current URL: {self.driver.current_url}")
            
        except Exception as e:
            print(f"❌ Login error: {e}")
            print("You can login manually in the browser window...")
            input("Press Enter after logging in manually to continue...")
    
    def download_pdf_for_date(self, date: datetime) -> Path:
        """
        Download PDF for a specific date.
        
        Args:
            date: Date to download material for
            
        Returns:
            Path to downloaded PDF file
        """
        try:
            # Navigate to the quarterly page
            url = f"{self.config.SU101_BASE_URL}/2026q1"
            print(f"Navigating to: {url}")
            self.driver.get(url)
            time.sleep(2)
            
            # Format date for searching
            date_str = date.strftime("%m/%d/%Y")
            date_str_alt = date.strftime("%Y-%m-%d")
            date_str_alt2 = date.strftime("%m/%d")
            date_str_cn = date.strftime("%m月%d日")
            
            print(f"Looking for date: {date_str} (or {date_str_alt}, {date_str_alt2}, {date_str_cn})")
            
            # Count files before download
            files_before = set(self.config.DOWNLOADS_DIR.glob("*.pdf"))
            
            # Try multiple strategies to find the date link
            date_link = None
            wait = WebDriverWait(self.driver, 10)
            
            link_patterns = [
                f"//a[contains(text(), '{date_str}')]",
                f"//a[contains(text(), '{date_str_alt}')]",
                f"//a[contains(text(), '{date_str_alt2}')]",
                f"//a[contains(text(), '{date_str_cn}')]",
                f"//a[contains(@href, '{date.strftime('%Y%m%d')}')]",
                f"//a[contains(@href, '{date_str_alt}')]",
            ]
            
            for pattern in link_patterns:
                try:
                    date_link = wait.until(EC.element_to_be_clickable((By.XPATH, pattern)))
                    print(f"✓ Found date link with pattern: {pattern}")
                    break
                except TimeoutException:
                    continue
            
            if not date_link:
                print(f"⚠️  Could not find link for {date_str}")
                print("Available links on page:")
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links[:20]:  # Show first 20 links
                    print(f"  - {link.text[:50]} | href: {link.get_attribute('href')}")
                return None
            
            # Click the date link
            self.driver.execute_script("arguments[0].scrollIntoView(true);", date_link)
            time.sleep(0.5)
            date_link.click()
            print("Clicked date link, waiting for page to load...")
            time.sleep(2)
            
            # Look for PDF download link/button
            pdf_patterns = [
                "//a[contains(@href, '.pdf')]",
                "//a[contains(text(), 'PDF')]",
                "//a[contains(text(), 'pdf')]",
                "//a[contains(text(), '下载')]",  # Chinese "download"
                "//button[contains(text(), 'PDF')]",
                "//a[contains(@class, 'download')]",
            ]
            
            pdf_button = None
            for pattern in pdf_patterns:
                try:
                    pdf_button = wait.until(EC.element_to_be_clickable((By.XPATH, pattern)))
                    print(f"✓ Found PDF button with pattern: {pattern}")
                    break
                except TimeoutException:
                    continue
            
            if not pdf_button:
                print("⚠️  Could not find PDF download button")
                print(f"Current URL: {self.driver.current_url}")
                print("Available links:")
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links[:20]:
                    href = link.get_attribute('href')
                    if href and ('.pdf' in href or 'download' in href.lower()):
                        print(f"  - {link.text} | href: {href}")
                return None
            
            # Click PDF download
            self.driver.execute_script("arguments[0].scrollIntoView(true);", pdf_button)
            time.sleep(0.5)
            pdf_button.click()
            print("Clicked PDF download button")
            
            # Wait for download to complete
            print("Waiting for download to complete...")
            max_wait = 30
            for i in range(max_wait):
                time.sleep(1)
                files_after = set(self.config.DOWNLOADS_DIR.glob("*.pdf"))
                new_files = files_after - files_before
                
                if new_files:
                    downloaded_file = list(new_files)[0]
                    # Rename to standard format
                    expected_filename = f"{date.strftime('%Y%m%d')}.pdf"
                    target_path = self.config.DOWNLOADS_DIR / expected_filename
                    
                    if downloaded_file != target_path:
                        downloaded_file.rename(target_path)
                        downloaded_file = target_path
                    
                    print(f"✅ Downloaded: {downloaded_file}")
                    return downloaded_file
            
            print(f"⏱️  Download timeout after {max_wait} seconds")
            return None
            
        except Exception as e:
            print(f"❌ Error downloading PDF for {date_str}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def download_date_range(self, start_date: str, end_date: str):
        """
        Download PDFs for a range of dates.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        
        total_days = (end - start).days + 1
        print(f"\n{'='*60}")
        print(f"📥 SU101 Downloader")
        print(f"{'='*60}")
        print(f"Date range: {start_date} to {end_date}")
        print(f"Total days: {total_days}")
        print(f"Download directory: {self.config.DOWNLOADS_DIR}")
        print(f"{'='*60}\n")
        
        # Login once
        self.login()
        
        # Download each day
        current_date = start
        downloaded_count = 0
        failed_dates = []
        
        while current_date <= end:
            print(f"\n[{downloaded_count + 1}/{total_days}] Processing {current_date.strftime('%Y-%m-%d')}...")
            pdf_path = self.download_pdf_for_date(current_date)
            
            if pdf_path and pdf_path.exists():
                downloaded_count += 1
            else:
                failed_dates.append(current_date.strftime('%Y-%m-%d'))
            
            # Move to next day
            current_date += timedelta(days=1)
            
            # Small delay between downloads
            time.sleep(2)
        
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
        if self.driver:
            self.driver.quit()
            print("\n🔒 Browser closed")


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
