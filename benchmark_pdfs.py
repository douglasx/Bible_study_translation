"""Generate translated PDFs from benchmark results."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pdf_processor import PDFProcessor

PDF_PATH = Path("downloads/20260107.pdf")
BENCH_DIR = Path("output/benchmark")
MODELS = ["claude-opus-4-6", "claude-sonnet-4-6"]


def main():
    processor = PDFProcessor()
    blocks = processor.extract_text_with_layout(PDF_PATH)

    for model in MODELS:
        bench_file = BENCH_DIR / f"bench_{model}.json"
        if not bench_file.exists():
            print(f"Skipping {model}: no benchmark data")
            continue

        data = json.loads(bench_file.read_text(encoding="utf-8"))
        translations = [p["translated"] for p in data["pairs"]]

        out_pdf = BENCH_DIR / f"translated_20260107_{model}.pdf"
        print(f"\nGenerating PDF for {model}...")
        processor.create_translated_pdf(PDF_PATH, blocks, translations, out_pdf)
        print(f"  Saved: {out_pdf}")


if __name__ == "__main__":
    main()
