"""Test downloading PDFs using requests library instead of Selenium."""

import requests
import time
from pathlib import Path
from datetime import datetime

def test_requests_download():
    """Test direct HTTP download with requests library."""
    
    downloads_dir = Path(__file__).parent / "downloads"
    
    # Test URL for 2026-01-16
    date = datetime(2026, 1, 16)
    year = date.year
    quarter = "q1"
    month = date.strftime("%m")
    day = date.strftime("%d")
    
    url = f"https://www.su101.net/su101/{year}{quarter}/big5/{month}%E6%9C%88{day}%E6%97%A5.pdf"
    
    print(f"Testing requests download...")
    print(f"URL: {url}")
    print(f"Download directory: {downloads_dir}\n")
    
    try:
        # Create session with headers
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })
        
        # First visit homepage
        print("Visiting homepage...")
        homepage_response = session.get("https://www.su101.net")
        print(f"Homepage status: {homepage_response.status_code}")
        time.sleep(2)
        
        # Now try to download PDF
        print(f"\nDownloading PDF...")
        response = session.get(url, stream=True, timeout=180)
        
        if response.status_code == 200:
            filename = downloads_dir / f"{date.strftime('%Y%m%d')}.pdf"
            
            # Download with progress
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(filename, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            print(f"\rProgress: {progress:.1f}% ({downloaded}/{total_size} bytes)", end='')
            
            print(f"\n✅ Downloaded: {filename}")
            print(f"File size: {filename.stat().st_size} bytes")
        else:
            print(f"❌ Failed: HTTP {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_requests_download()
