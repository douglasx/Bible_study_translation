"""Main application for Bible Study Translation."""

import argparse
import json
from pathlib import Path
from datetime import datetime, timedelta
from config import Config
from downloader import SU101Downloader
from pdf_processor import PDFProcessor
from translator import ClaudeTranslator, GeminiTranslator, HybridTranslator

_TRANSLATOR_CHOICES = ("claude", "gemini", "hybrid")


def _build_translator(choice: str):
    """Instantiate the requested translator. Raises ValueError for unknown choices."""
    if choice == "claude":
        return ClaudeTranslator()
    if choice == "gemini":
        return GeminiTranslator()
    if choice == "hybrid":
        return HybridTranslator()
    raise ValueError(f"Unknown translator '{choice}'. Choose from: {', '.join(_TRANSLATOR_CHOICES)}")


class BibleStudyTranslator:
    """Main application coordinating download, translation, and PDF generation."""

    def __init__(self, download_only: bool = False, translator: str = "claude",
                 debug: bool = False):
        """Initialize the translator with all components.

        Args:
            download_only: Skip translation initialisation when only downloading.
            translator:    Which translation backend to use: 'claude', 'gemini', or 'hybrid'.
            debug:         If True, write intermediate checkpoint files to output/.
        """
        Config.validate()
        self.downloader = SU101Downloader()
        self.download_only = download_only
        self.debug = debug

        if not download_only:
            self.processor = PDFProcessor()
            self.translator = _build_translator(translator)
            print(f"Using translator: {translator}")
            if debug:
                print("[DEBUG] Checkpoint files will be written to:", Config.OUTPUT_DIR)
    
    def process_single_pdf(self, pdf_path: Path) -> Path:
        """
        Process a single PDF: extract text spans, translate via Claude,
        and produce a format-preserving translated PDF using in-place redactions.

        When self.debug is True, three checkpoint files are written to output/:
          <stem>_cp1_spans.json       — every extracted span (page, text, bbox, font)
          <stem>_cp2_translations.json — original → translated pairs per span
          <stem>_cp3_insertions.json  — per-span insertion result (ok/shrunk/overflow)

        Args:
            pdf_path: Path to input PDF.

        Returns:
            Path to translated PDF, or None on failure.
        """
        print(f"\n{'='*60}")
        print(f"Processing: {pdf_path.name}")
        print(f"{'='*60}")

        stem = pdf_path.stem
        output_path = Config.TRANSLATED_DIR / f"translated_{pdf_path.name}"
        debug_dir = Config.OUTPUT_DIR if self.debug else None

        # ── Checkpoint 1: Extraction ─────────────────────────────────
        print("Step 1: Extracting text blocks...")
        text_blocks = self.processor.extract_text_with_layout(pdf_path)

        if not text_blocks:
            print("❌ No text extracted")
            return None

        if self.debug:
            cp1_path = debug_dir / f"{stem}_cp1_blocks.json"
            by_page: dict = {}
            for blk in text_blocks:
                by_page.setdefault(str(blk["page"]), []).append({
                    "text": blk["text"][:120],
                    "font": blk["font"],
                    "size": round(blk["size"], 2),
                    "bbox": [round(v, 1) for v in blk["bbox"]],
                    "bbox_w": round(blk["bbox"][2] - blk["bbox"][0], 1),
                    "bbox_h": round(blk["bbox"][3] - blk["bbox"][1], 1),
                })
            cp1_path.write_text(
                json.dumps({"total_blocks": len(text_blocks), "by_page": by_page},
                           ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            for pg, blks in by_page.items():
                print(f"  [Checkpoint 1] Page {pg}: {len(blks)} blocks extracted")
            print(f"  [Checkpoint 1] Full extraction log: {cp1_path}")

        # ── Checkpoint 2: Translation ────────────────────────────────
        print("Step 2: Translating text with Claude...")
        chinese_texts = [blk["text"] for blk in text_blocks]
        translated_texts = self.translator.translate_batch(chinese_texts)

        if self.debug:
            cp2_path = debug_dir / f"{stem}_cp2_translations.json"
            pairs = [
                {
                    "page": text_blocks[i]["page"],
                    "original": chinese_texts[i],
                    "translated": translated_texts[i],
                    "status": "ok" if translated_texts[i] else "empty",
                }
                for i in range(len(chinese_texts))
            ]
            empty = sum(1 for p in pairs if p["status"] == "empty")
            cp2_path.write_text(
                json.dumps({"total": len(pairs), "empty": empty, "pairs": pairs},
                           ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            print(f"  [Checkpoint 2] {len(pairs)} blocks translated, {empty} empty")
            print(f"  [Checkpoint 2] Full translation log: {cp2_path}")

        # ── Checkpoint 3: PDF insertion (logged inside create_translated_pdf) ──
        cp3_path = (debug_dir / f"{stem}_cp3_insertions.json") if self.debug else None

        print("Step 3: Generating format-preserving translated PDF...")
        success = self.processor.create_translated_pdf(
            pdf_path,
            text_blocks,
            translated_texts,
            output_path,
            debug_log_path=cp3_path,
        )

        if success:
            print(f"✅ Completed: {output_path}")
            return output_path

        print("❌ Failed to create translated PDF")
        return None
    
    def run_full_pipeline(self, start_date: str = None, end_date: str = None):
        """
        Run the complete pipeline: download, translate, and generate PDFs.
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        """
        start_date = start_date or Config.START_DATE
        end_date = end_date or Config.END_DATE
        
        print(f"\n🔷 Bible Study Translation Pipeline 🔷")
        print(f"{'='*60}")
        print(f"Date Range: {start_date} to {end_date}\n")
        
        try:
            # Step 1: Download PDFs
            print("Phase 1: Downloading PDFs...")
            self.downloader.download_date_range(start_date, end_date)
            
            # Step 2: Process each downloaded PDF
            print("\nPhase 2: Translating PDFs...")

            # Only translate PDFs that fall within the requested date range
            start = datetime.strptime(start_date, "%Y-%m-%d")
            end = datetime.strptime(end_date, "%Y-%m-%d")
            expected_names = set()
            d = start
            while d <= end:
                expected_names.add(f"{d.strftime('%Y%m%d')}.pdf")
                d += timedelta(days=1)

            pdf_files = sorted(
                p for p in Config.DOWNLOADS_DIR.glob("*.pdf")
                if p.name in expected_names
            )
            
            if not pdf_files:
                print("❌ No PDFs found to translate")
                return
            
            translated_count = 0
            for pdf_file in pdf_files:
                result = self.process_single_pdf(pdf_file)
                if result:
                    translated_count += 1
            
            print(f"\n{'='*60}")
            print(f"🎉 Pipeline Complete!")
            print(f"Translated {translated_count}/{len(pdf_files)} PDFs")
            print(f"Output directory: {Config.TRANSLATED_DIR}")
            
        finally:
            self.downloader.close()
    
    def translate_existing_pdfs(self):
        """Translate PDFs that have already been downloaded."""
        print("Translating existing PDFs...")
        
        pdf_files = sorted(Config.DOWNLOADS_DIR.glob("*.pdf"))
        
        if not pdf_files:
            print("No PDFs found in downloads directory")
            return
        
        for pdf_file in pdf_files:
            self.process_single_pdf(pdf_file)


def main():
    """Command-line interface."""
    parser = argparse.ArgumentParser(
        description="Bible Study Translation Tool"
    )
    parser.add_argument(
        "mode",
        choices=["download", "translate", "full"],
        help="Mode: download PDFs, translate existing, or run full pipeline"
    )
    parser.add_argument(
        "-s", "--start-date",
        help="Start date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "-e", "--end-date",
        help="End date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "-f", "--file",
        help="Translate a specific PDF file"
    )
    parser.add_argument(
        "-t", "--translator",
        choices=_TRANSLATOR_CHOICES,
        default="claude",
        help="Translation backend to use (default: claude)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Write checkpoint JSON files to output/ for debugging"
    )

    args = parser.parse_args()

    try:
        download_only = (args.mode == "download")
        translator = BibleStudyTranslator(
            download_only=download_only,
            translator=args.translator,
            debug=args.debug,
        )
        
        if args.mode == "download":
            translator.downloader.download_date_range(
                args.start_date or Config.START_DATE,
                args.end_date or Config.END_DATE
            )
            translator.downloader.close()
            
        elif args.mode == "translate":
            if args.file:
                pdf_path = Path(args.file)
                translator.process_single_pdf(pdf_path)
            else:
                translator.translate_existing_pdfs()
                
        elif args.mode == "full":
            translator.run_full_pipeline(args.start_date, args.end_date)
            
    except ValueError as e:
        print(f"❌ Configuration Error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()
