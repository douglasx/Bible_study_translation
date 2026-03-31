"""Download only missing Q1 2026 PDFs with stealth anti-detection."""

import time
import random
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

        if not filepath.exists() or filepath.stat().st_size < 10000:
            missing_dates.append(current)

        current += timedelta(days=1)

    return missing_dates


if __name__ == "__main__":
    start = datetime(2026, 1, 1)
    end = datetime(2026, 3, 31)

    missing_dates = get_missing_dates(start, end)

    if not missing_dates:
        print("🎉 All Q1 2026 PDFs are already downloaded!")
        sys.exit(0)

    # Shuffle to avoid sequential date patterns that look like a bot
    random.shuffle(missing_dates)

    print(f"\n{'='*60}")
    print(f"📥 Download Missing Q1 2026 PDFs (stealth mode)")
    print(f"{'='*60}")
    print(f"Total missing  : {len(missing_dates)}")
    print(f"Order          : randomised")
    print(f"{'='*60}\n")

    response = input("Proceed? (yes/no): ")
    if response.lower() not in ["yes", "y"]:
        print("Cancelled.")
        sys.exit(0)

    Config.validate()

    downloader = SU101Downloader()
    downloaded_count = 0
    failed_dates = []

    try:
        for i, date in enumerate(missing_dates, 1):
            print(f"\n[{i}/{len(missing_dates)}] {date.strftime('%Y-%m-%d')}…")

            try:
                pdf_path = downloader.download_pdf_for_date(date)

                if pdf_path and pdf_path.exists() and pdf_path.stat().st_size > 10000:
                    downloaded_count += 1
                    print(f"  ✅ Total OK: {downloaded_count}/{len(missing_dates)}")
                else:
                    failed_dates.append(date.strftime("%Y-%m-%d"))
                    print(f"  ❌ Failed")
            except Exception as e:
                failed_dates.append(date.strftime("%Y-%m-%d"))
                print(f"  ❌ {e}")

            # Variable wait between downloads
            if i < len(missing_dates):
                if random.random() < 0.15:
                    wait = random.uniform(60, 180)
                    print(f"\n  ☕ Longer break ({wait:.0f}s)…")
                else:
                    wait = random.uniform(10, 45)
                    print(f"\n  ⏸️  Waiting {wait:.0f}s…")
                time.sleep(wait)

        print(f"\n{'='*60}")
        print(f"📊 Download Summary")
        print(f"{'='*60}")
        print(f"✅ Downloaded : {downloaded_count}/{len(missing_dates)}")

        if failed_dates:
            failed_dates.sort()
            print(f"❌ Failed     : {len(failed_dates)}")
            for d in failed_dates:
                print(f"  - {d}")

        print(f"\nFiles in: {Config.DOWNLOADS_DIR}")

    finally:
        downloader.close()
