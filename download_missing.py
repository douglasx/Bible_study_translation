"""Download only missing Q1 2026 PDFs."""

from datetime import datetime, timedelta
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import Config
from downloader import SU101Downloader


def get_missing_dates(start_date: datetime, end_date: datetime):
    """Get list of missing dates in the range."""
    downloads_dir = Config.DOWNLOADS_DIR
    missing_dates = []
    
    current = start_date
    while current <= end_date:
        filename = f"{current.strftime('%Y%m%d')}.pdf"
        filepath = downloads_dir / filename
        
        # Check if file doesn't exist or is too small (incomplete)
        if not filepath.exists() or filepath.stat().st_size < 10000:
            missing_dates.append(current)
        
        current += timedelta(days=1)
    
    return missing_dates


if __name__ == "__main__":
    # Q1 2026 date range
    start = datetime(2026, 1, 1)
    end = datetime(2026, 3, 31)
    
    # Get missing dates
    missing_dates = get_missing_dates(start, end)
    
    if not missing_dates:
        print("🎉 All Q1 2026 PDFs are already downloaded!")
        sys.exit(0)
    
    print(f"\n{'='*60}")
    print(f"📥 Download Missing Q1 2026 PDFs")
    print(f"{'='*60}")
    print(f"Total missing: {len(missing_dates)}")
    print(f"First missing: {missing_dates[0].strftime('%Y-%m-%d')}")
    print(f"Last missing: {missing_dates[-1].strftime('%Y-%m-%d')}")
    print(f"Estimated time: {len(missing_dates) * 6 / 60:.1f} hours")
    print(f"{'='*60}\n")
    
    # Confirm before proceeding
    response = input("Do you want to proceed with downloading? (yes/no): ")
    if response.lower() not in ['yes', 'y']:
        print("Cancelled.")
        sys.exit(0)
    
    # Validate config
    Config.validate()
    
    # Initialize downloader
    downloader = SU101Downloader()
    downloaded_count = 0
    failed_dates = []
    
    try:
        for i, date in enumerate(missing_dates, 1):
            print(f"\n[{i}/{len(missing_dates)}] Processing {date.strftime('%Y-%m-%d')}...")
            
            try:
                pdf_path = downloader.download_pdf_for_date(date)
                
                if pdf_path and pdf_path.exists():
                    downloaded_count += 1
                    print(f"  ✅ Success! Total downloaded: {downloaded_count}/{len(missing_dates)}")
                else:
                    failed_dates.append(date.strftime('%Y-%m-%d'))
                    print(f"  ❌ Failed!")
            except Exception as e:
                failed_dates.append(date.strftime('%Y-%m-%d'))
                print(f"  ❌ Exception: {str(e)}")
            
            # 5-minute wait between downloads (except after the last one)
            if i < len(missing_dates):
                wait_minutes = 5
                wait_seconds = wait_minutes * 60
                print(f"\n  ⏸️  Waiting {wait_minutes} minutes before next download...")
                print(f"  ⏰ Will resume at {(datetime.now() + timedelta(seconds=wait_seconds)).strftime('%H:%M:%S')}")
                
                import time
                time.sleep(wait_seconds)
        
        print(f"\n{'='*60}")
        print(f"📊 Download Summary")
        print(f"{'='*60}")
        print(f"✅ Successfully downloaded: {downloaded_count}/{len(missing_dates)}")
        
        if failed_dates:
            print(f"❌ Failed downloads: {len(failed_dates)}")
            print("Failed dates:")
            for date in failed_dates:
                print(f"  - {date}")
        
        print(f"\nFiles saved to: {Config.DOWNLOADS_DIR}")
        
    finally:
        downloader.close()
