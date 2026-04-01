#!/usr/bin/env python3
"""Download Bible study PDFs from SU101 for a date range, then translate them.

Usage:
    python download_and_translate.py -s 2026-01-01 -e 2026-01-31
    python download_and_translate.py -s 2026-02-01 -e 2026-02-28 -t gemini
    python download_and_translate.py -s 2026-01-01 -e 2026-01-07 --debug

Downloads go to  downloads/
Translations go to  translated/
"""

import argparse
import sys
from pathlib import Path

# Ensure src/ is importable
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from config import Config
from main import BibleStudyTranslator, _TRANSLATOR_CHOICES


def main():
    parser = argparse.ArgumentParser(
        description="Download SU101 Bible study PDFs and translate them."
    )
    parser.add_argument(
        "-s", "--start-date",
        default=Config.START_DATE,
        help=f"Start date YYYY-MM-DD (default: {Config.START_DATE})",
    )
    parser.add_argument(
        "-e", "--end-date",
        default=Config.END_DATE,
        help=f"End date YYYY-MM-DD (default: {Config.END_DATE})",
    )
    parser.add_argument(
        "-t", "--translator",
        choices=_TRANSLATOR_CHOICES,
        default="claude",
        help="Translation backend (default: claude)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Write checkpoint JSON files to output/ for debugging",
    )
    args = parser.parse_args()

    app = BibleStudyTranslator(
        download_only=False,
        translator=args.translator,
        debug=args.debug,
    )

    try:
        # ── Phase 1: Download ────────────────────────────────────────
        print("Phase 1: Downloading PDFs…")
        app.downloader.download_date_range(args.start_date, args.end_date)

        # ── Phase 2: Translate newly-downloaded files ────────────────
        print("\nPhase 2: Translating downloaded PDFs…")

        # Build the set of date-stamped filenames that fall in the range
        from datetime import datetime, timedelta
        start = datetime.strptime(args.start_date, "%Y-%m-%d")
        end = datetime.strptime(args.end_date, "%Y-%m-%d")
        expected_names = set()
        d = start
        while d <= end:
            expected_names.add(f"{d.strftime('%Y%m%d')}.pdf")
            d += timedelta(days=1)

        # Collect PDFs that exist in downloads/ and match the date range
        pdf_files = sorted(
            p for p in Config.DOWNLOADS_DIR.glob("*.pdf")
            if p.name in expected_names
        )

        if not pdf_files:
            print("No PDFs were downloaded for the given date range.")
            return

        success = 0
        skipped = 0
        for pdf in pdf_files:
            translated_path = Config.TRANSLATED_DIR / f"translated_{pdf.name}"
            if translated_path.exists():
                print(f"⏭️  Already translated: {pdf.name}")
                skipped += 1
                continue
            result = app.process_single_pdf(pdf)
            if result:
                success += 1

        total = len(pdf_files) - skipped
        print(f"\n{'='*60}")
        print(f"🎉 Pipeline Complete!")
        print(f"   Downloaded : {len(pdf_files)} PDF(s) in range")
        print(f"   Translated : {success}/{total} (skipped {skipped} already done)")
        print(f"   Downloads  : {Config.DOWNLOADS_DIR}")
        print(f"   Translated : {Config.TRANSLATED_DIR}")

    finally:
        app.downloader.close()


if __name__ == "__main__":
    main()
