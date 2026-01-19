"""Check which Q1 2026 PDFs are missing and need to be downloaded."""

from datetime import datetime, timedelta
from pathlib import Path

# Q1 2026: Jan 1 - Mar 31
start_date = datetime(2026, 1, 1)
end_date = datetime(2026, 3, 31)

downloads_dir = Path(__file__).parent / "downloads"

# Generate all expected dates
expected_dates = []
current = start_date
while current <= end_date:
    expected_dates.append(current)
    current += timedelta(days=1)

# Check which files exist
existing_files = set()
missing_dates = []

for date in expected_dates:
    filename = f"{date.strftime('%Y%m%d')}.pdf"
    filepath = downloads_dir / filename
    
    if filepath.exists() and filepath.stat().st_size > 10000:  # > 10KB
        existing_files.add(date.strftime('%Y-%m-%d'))
    else:
        missing_dates.append(date.strftime('%Y-%m-%d'))

print(f"{'='*60}")
print(f"Q1 2026 Download Status (Jan 1 - Mar 31, 2026)")
print(f"{'='*60}")
print(f"Total days in Q1 2026: {len(expected_dates)}")
print(f"✅ Successfully downloaded: {len(existing_files)}")
print(f"❌ Missing: {len(missing_dates)}")
print(f"{'='*60}\n")

if missing_dates:
    print("Missing dates:")
    for i, date in enumerate(missing_dates, 1):
        print(f"  {i:2d}. {date}")
    
    print(f"\n{'='*60}")
    print(f"Estimated time to download missing PDFs:")
    print(f"  {len(missing_dates)} PDFs × 6 minutes = {len(missing_dates) * 6 / 60:.1f} hours")
    print(f"{'='*60}\n")
    
    # Generate download command
    print("To download missing PDFs, update your .env file with:")
    print(f"  START_DATE={missing_dates[0]}")
    print(f"  END_DATE={missing_dates[-1]}")
    print("\nThen run: python src/downloader.py")
else:
    print("🎉 All Q1 2026 PDFs are already downloaded!")
