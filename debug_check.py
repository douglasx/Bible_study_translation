"""Quick debug script: compare extracted spans vs raw page text."""
import json
import fitz
from pathlib import Path

pdf_path = Path("downloads/20260101.pdf")
cp1_path = Path("output/20260101_cp1_spans.json")

# Load checkpoint 1
cp1 = json.load(open(cp1_path, encoding="utf-8"))
print(f"=== Checkpoint 1: {cp1['total_spans']} total spans ===")
for pg, spans in cp1["by_page"].items():
    print(f"\n  Page {pg}: {len(spans)} spans extracted by get_text('dict')")

# Now compare with raw get_text() per page
doc = fitz.open(pdf_path)
for i, page in enumerate(doc):
    raw = page.get_text()
    lines = [l for l in raw.splitlines() if l.strip()]
    dict_spans = len(cp1["by_page"].get(str(i), []))

    print(f"\n--- Page {i} ---")
    print(f"  get_text() lines:  {len(lines)}")
    print(f"  get_text('dict'):  {dict_spans} spans")

    # Also check rawdict for images with embedded text
    blocks = page.get_text("dict")["blocks"]
    img_blocks = [b for b in blocks if b.get("type") == 1]  # image blocks
    txt_blocks = [b for b in blocks if "lines" in b]
    print(f"  Text blocks: {len(txt_blocks)},  Image blocks: {len(img_blocks)}")

    # Show first 10 lines from raw text
    print("  First 10 raw text lines:")
    for line in lines[:10]:
        print(f"    {line}")

    # Show last 10 lines
    if len(lines) > 10:
        print(f"  Last 10 raw text lines:")
        for line in lines[-10:]:
            print(f"    {line}")

doc.close()

# Check CP3 insertion stats
cp3_path = Path("output/20260101_cp3_insertions.json")
if cp3_path.exists():
    cp3 = json.load(open(cp3_path, encoding="utf-8"))
    print(f"\n=== Checkpoint 3: {len(cp3)} insertion records ===")
    from collections import Counter
    by_page_status = {}
    for rec in cp3:
        pg = rec["page"]
        st = rec["status"]
        by_page_status.setdefault(pg, Counter())[st] += 1
    for pg in sorted(by_page_status):
        print(f"  Page {pg}: {dict(by_page_status[pg])}")
        # Show overflow_fallback entries
        fallbacks = [r for r in cp3 if r["page"] == pg and r["status"] == "overflow_fallback"]
        for fb in fallbacks[:5]:
            print(f"    OVERFLOW: bbox_area={fb['bbox_area']} "
                  f"orig={fb['original_text'][:30]!r} "
                  f"trans={fb['translated_text'][:40]!r}")
