"""Benchmark Claude models on Bible study PDF translation.

Compares translation quality and speed across multiple Claude models
using the same extracted text blocks from a single PDF.
"""

import json
import time
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

import anthropic
from config import Config
from pdf_processor import PDFProcessor
from translator import _SYSTEM_PROMPT

MODELS = [
    "claude-opus-4-6",
    "claude-sonnet-4-6",
]

PDF_PATH = Path("downloads/20260107.pdf")
OUTPUT_DIR = Path("output/benchmark")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def translate_batch_with_model(client, model: str, texts: list[str],
                               batch_size: int = 20) -> tuple[list[str], float]:
    """Translate texts using a specific model. Returns (translations, elapsed_seconds)."""
    results = []
    t0 = time.time()
    total = len(texts)

    for start in range(0, total, batch_size):
        chunk = texts[start:start + batch_size]
        numbered = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(chunk))
        prompt = (
            "Translate each numbered item from Chinese to English. "
            "Return ONLY the numbered translations in the same format, one per line.\n\n"
            f"{numbered}"
        )
        message = client.messages.create(
            model=model,
            max_tokens=4096,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()

        # Parse numbered lines
        lines = raw.splitlines()
        for i in range(len(chunk)):
            prefix = f"{i + 1}."
            found = False
            for line in lines:
                s = line.strip()
                if s.startswith(prefix):
                    results.append(s[len(prefix):].strip())
                    found = True
                    break
            if not found:
                results.append(chunk[i])  # fallback to original

        # Track token usage
        print(f"    batch {start + 1}–{min(start + len(chunk), total)}/{total}  "
              f"in={message.usage.input_tokens} out={message.usage.output_tokens}")

    elapsed = time.time() - t0
    return results, elapsed


def main():
    print("=" * 60)
    print("Claude Model Benchmark — Bible Study Translation")
    print("=" * 60)

    # Extract blocks once
    processor = PDFProcessor()
    blocks = processor.extract_text_with_layout(PDF_PATH)
    texts = [b["text"] for b in blocks]
    print(f"\nSource: {PDF_PATH.name}  ({len(blocks)} blocks, "
          f"{sum(len(t) for t in texts)} chars)\n")

    client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    results_summary = []

    for model in MODELS:
        print(f"\n{'─' * 50}")
        print(f"Model: {model}")
        print(f"{'─' * 50}")

        try:
            translations, elapsed = translate_batch_with_model(
                client, model, texts
            )

            # Save full translations
            out_file = OUTPUT_DIR / f"bench_{model}.json"
            pairs = [
                {"original": texts[i], "translated": translations[i]}
                for i in range(len(texts))
            ]
            out_file.write_text(
                json.dumps({
                    "model": model,
                    "elapsed_seconds": round(elapsed, 2),
                    "block_count": len(blocks),
                    "pairs": pairs,
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            summary = {
                "model": model,
                "elapsed_s": round(elapsed, 2),
                "blocks": len(blocks),
                "avg_s_per_block": round(elapsed / len(blocks), 3),
                "total_output_chars": sum(len(t) for t in translations),
            }
            results_summary.append(summary)

            print(f"  ✅ {elapsed:.1f}s total  |  "
                  f"{elapsed / len(blocks):.2f}s/block  |  "
                  f"{sum(len(t) for t in translations)} output chars")
            print(f"  Saved: {out_file}")

        except Exception as e:
            print(f"  ❌ Failed: {e}")
            results_summary.append({"model": model, "error": str(e)})

    # Print comparison table
    print(f"\n{'=' * 60}")
    print("COMPARISON SUMMARY")
    print(f"{'=' * 60}")
    print(f"{'Model':<40} {'Time':>7} {'s/blk':>7} {'OutChars':>9}")
    print("-" * 65)
    for s in results_summary:
        if "error" in s:
            print(f"{s['model']:<40} {'ERROR':>7}")
        else:
            print(f"{s['model']:<40} {s['elapsed_s']:>6.1f}s "
                  f"{s['avg_s_per_block']:>6.3f}s {s['total_output_chars']:>9}")

    # Save summary
    summary_path = OUTPUT_DIR / "benchmark_summary.json"
    summary_path.write_text(
        json.dumps(results_summary, indent=2), encoding="utf-8"
    )
    print(f"\nFull results saved to {OUTPUT_DIR}/")

    # Side-by-side sample (first 3 content blocks, skip underlines)
    content_indices = [
        i for i, t in enumerate(texts)
        if not t.startswith("_") and len(t.strip()) > 10
    ][:3]

    if content_indices and len(results_summary) > 1:
        print(f"\n{'=' * 60}")
        print("SAMPLE SIDE-BY-SIDE (first 3 content blocks)")
        print(f"{'=' * 60}")
        for idx in content_indices:
            print(f"\n  Original: {texts[idx][:80]}...")
            for s in results_summary:
                if "error" in s:
                    continue
                model = s["model"]
                bench = json.load(open(OUTPUT_DIR / f"bench_{model}.json"))
                trans = bench["pairs"][idx]["translated"]
                short_name = model.split("-202")[0]
                print(f"  {short_name:<25}: {trans[:80]}...")


if __name__ == "__main__":
    main()
