"""Main application for Bible Study Translation."""

import argparse
from pathlib import Path
from config import Config
from downloader import SU101Downloader
from pdf_processor import PDFProcessor
from translator import HybridTranslator


class BibleStudyTranslator:
    """Main application coordinating download, translation, and PDF generation."""
    
    def __init__(self, download_only=False):
        """Initialize the translator with all components."""
        Config.validate()
        self.downloader = SU101Downloader()
        self.download_only = download_only
        
        # Only initialize translation components if needed
        if not download_only:
            self.processor = PDFProcessor()
            self.translator = HybridTranslator()
    
    def process_single_pdf(self, pdf_path: Path, use_document_api: bool = True) -> Path:
        """
        Process a single PDF: extract, translate, and generate new PDF.
        
        Args:
            pdf_path: Path to input PDF
            use_document_api: If True, use BabelDOC's document API (better format preservation)
            
        Returns:
            Path to translated PDF
        """
        print(f"\n{'='*60}")
        print(f"Processing: {pdf_path.name}")
        print(f"{'='*60}")
        
        output_filename = f"translated_{pdf_path.name}"
        output_path = Config.TRANSLATED_DIR / output_filename
        
        # Try BabelDOC's document translation API first (best format preservation)
        if use_document_api:
            print("Attempting direct document translation with BabelDOC...")
            if self.translator.translate_document(str(pdf_path), str(output_path)):
                print(f"✅ Completed: {output_path}")
                return output_path
            else:
                print("⚠️  Document API failed, falling back to text extraction method...")
        
        # Fallback: Extract text, translate, rebuild PDF
        # Step 1: Extract text with layout
        print("Step 1: Extracting text from PDF...")
        text_blocks = self.processor.extract_text_with_layout(pdf_path)
        
        if not text_blocks:
            print("❌ No text extracted")
            return None
        
        # Step 2: Translate text blocks
        print("Step 2: Translating text...")
        chinese_texts = [block["text"] for block in text_blocks]
        translated_texts = self.translator.translate_batch(chinese_texts)
        
        # Step 3: Create translated PDF
        print("Step 3: Generating translated PDF...")
        
        self.processor.create_translated_pdf(
            text_blocks,
            translated_texts,
            output_path
        )
        
        print(f"✅ Completed: {output_path}")
        return output_path
    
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
            pdf_files = sorted(Config.DOWNLOADS_DIR.glob("*.pdf"))
            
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
    
    args = parser.parse_args()
    
    try:
        # For download mode, skip translation initialization
        download_only = (args.mode == "download")
        translator = BibleStudyTranslator(download_only=download_only)
        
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
