#!/usr/bin/env python3
"""Translate all existing PDFs in the downloads/ folder.

Usage:
    python translate_all.py                     # translate all, Claude backend
    python translate_all.py -t gemini           # use Gemini backend
    python translate_all.py --debug             # write checkpoint JSONs to output/

Already-translated PDFs (those with a matching translated_*.pdf in translated/)
are skipped automatically.
"""

import argparse
import sys
from pathlib import Path

# Ensure src/ is importable
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from config import Config
from pdf_processor import PDFProcessor
from translator import ClaudeTranslator, GeminiTranslator, HybridTranslator
from main import BibleStudyTranslator, _TRANSLATOR_CHOICES


def main():
    parser = argparse.ArgumentParser(
        description="Translate all downloaded PDFs in the downloads/ folder."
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

    pdf_files = sorted(Config.DOWNLOADS_DIR.glob("*.pdf"))

    if not pdf_files:
        print("No PDFs found in", Config.DOWNLOADS_DIR)
        return

    # Filter out already-translated files
    todo = []
    for pdf in pdf_files:
        translated_path = Config.TRANSLATED_DIR / f"translated_{pdf.name}"
        if translated_path.exists():
            print(f"⏭️  Skipping (already translated): {pdf.name}")
        else:
            todo.append(pdf)

    if not todo:
        print("All PDFs are already translated.")
        return

    print(f"\n📝 {len(todo)} PDF(s) to translate  ({len(pdf_files) - len(todo)} skipped)")
    print(f"   Translator : {args.translator}")
    print(f"   Output dir : {Config.TRANSLATED_DIR}\n")

    app = BibleStudyTranslator(
        download_only=False,
        translator=args.translator,
        debug=args.debug,
    )

    success = 0
    for pdf in todo:
        result = app.process_single_pdf(pdf)
        if result:
            success += 1

    print(f"\n{'='*60}")
    print(f"✅ Translated {success}/{len(todo)} PDFs")
    print(f"   Output: {Config.TRANSLATED_DIR}")


if __name__ == "__main__":
    main()
