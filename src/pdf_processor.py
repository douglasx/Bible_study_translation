"""Module for extracting text from PDFs and creating translated PDFs."""

import json
import re
import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from config import Config

# Latin-compatible fallback fonts ordered by preference.
# PyMuPDF ships these built-in so no external files are needed.
_LATIN_FONTS = ["helv", "tiro", "cour"]

# Matches CJK, Latin, digits, or common punctuation.
# Blocks that contain NONE of these are garbled font artifacts and should be skipped.
_TRANSLATABLE_RE = re.compile(
    r'[\u4e00-\u9fff\u3400-\u4dbf'   # CJK Unified Ideographs
    r'a-zA-Z0-9'                      # Latin / digits
    r'\u3000-\u303f\uff00-\uffef]'    # CJK punctuation & fullwidth forms
)


class PDFProcessor:
    """Extract and process PDF content."""
    
    def __init__(self):
        """Initialize PDF processor."""
        pass
    
    def extract_text_with_layout(self, pdf_path: Path) -> List[Dict]:
        """
        Extract text **blocks** from PDF while preserving layout information.

        Spans inside the same typographic block are merged so that the
        returned bbox covers the full block area.  This gives the insertion
        step a much larger target rect and avoids overflow caused by trying
        to fit English text into a single-span bbox.

        Each returned dict contains:
            page         – 0-based page index
            page_width   – page width in points
            page_height  – page height in points
            text         – concatenated text of all spans in the block
            bbox         – (x0, y0, x1, y1) enclosing the whole block
            size         – predominant (most-used) font size in the block
            font         – predominant font name
            color        – predominant text colour (packed int)

        Args:
            pdf_path: Path to input PDF.

        Returns:
            List of block dicts.
        """
        from collections import Counter

        try:
            doc = fitz.open(pdf_path)
            all_blocks = []

            for page_num, page in enumerate(doc):
                pw = page.rect.width
                ph = page.rect.height
                raw_blocks = page.get_text("dict")["blocks"]

                for block in raw_blocks:
                    if "lines" not in block:
                        continue

                    lines_text = []
                    sizes: list = []
                    fonts: list = []
                    colors: list = []

                    for line in block["lines"]:
                        span_texts = []
                        for span in line["spans"]:
                            t = span["text"]
                            if not t.strip():
                                continue
                            span_texts.append(t)
                            sizes.append(round(span["size"], 2))
                            fonts.append(span["font"])
                            colors.append(span["color"])
                        if span_texts:
                            lines_text.append("".join(span_texts))

                    if not lines_text:
                        continue

                    full_text = "\n".join(lines_text)

                    # Skip garbled font-encoding artifacts (no CJK, Latin, or digits)
                    if not _TRANSLATABLE_RE.search(full_text):
                        continue

                    # Use block-level bbox from PyMuPDF
                    bbox = (block["bbox"][0], block["bbox"][1],
                            block["bbox"][2], block["bbox"][3])

                    # Predominant style (most common size/font/color)
                    size = Counter(sizes).most_common(1)[0][0]
                    font = Counter(fonts).most_common(1)[0][0]
                    color = Counter(colors).most_common(1)[0][0]

                    all_blocks.append({
                        "page": page_num,
                        "page_width": pw,
                        "page_height": ph,
                        "text": full_text,
                        "bbox": bbox,
                        "size": size,
                        "font": font,
                        "color": color,
                    })

            doc.close()
            print(f"Extracted {len(all_blocks)} text blocks from {pdf_path.name}")
            return all_blocks

        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            return []
    
    def extract_simple_text(self, pdf_path: Path) -> str:
        """
        Extract all text from PDF as a single string.
        
        Args:
            pdf_path: Path to input PDF
            
        Returns:
            Extracted text
        """
        try:
            doc = fitz.open(pdf_path)
            text = ""
            
            for page in doc:
                text += page.get_text()
            
            doc.close()
            return text
            
        except Exception as e:
            print(f"Error extracting text: {e}")
            return ""
    
    def create_translated_pdf(self, pdf_path: Path,
                              original_blocks: List[Dict],
                              translated_texts: List[str],
                              output_path: Path,
                              debug_log_path: Optional[Path] = None) -> bool:
        """
        Produce a translated PDF by redacting each original text block in-place
        and re-inserting the English translation at the same position.

        Operates at **block** level (not span level) so the target rect is
        the full block bbox — wide enough for English text with word-wrap.

        Strategy per block:
          1. Add a white-fill redaction annotation over the block bbox.
          2. Apply all redactions for the page at once (erases original glyphs).
          3. Insert the translated text into the block bbox using
             insert_textbox() which does automatic word-wrapping.

        Args:
            pdf_path:         Path to the original source PDF.
            original_blocks:  Block dicts from extract_text_with_layout().
            translated_texts: Translated strings in the same order.
            output_path:      Where to save the translated PDF.
            debug_log_path:   If set, write a JSON checkpoint-3 log.

        Returns:
            True on success, False on failure.
        """
        try:
            doc = fitz.open(pdf_path)
            insertion_log: List[Dict] = []

            # Group blocks by page
            pages: Dict[int, List[Tuple[Dict, str]]] = {}
            for blk, translation in zip(original_blocks, translated_texts):
                p = blk["page"]
                pages.setdefault(p, []).append((blk, translation or blk["text"]))

            for page_num, block_pairs in pages.items():
                page = doc[page_num]

                # --- Step 1: redact all block areas ---
                for blk, _ in block_pairs:
                    rect = fitz.Rect(blk["bbox"])
                    rect = rect + fitz.Rect(-1, -1, 1, 1)
                    page.add_redact_annot(rect, fill=(1, 1, 1))

                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

                # --- Step 2: insert translated text into each block bbox ---
                page_ok = page_shrunk = page_fallback = 0

                for blk, translation in block_pairs:
                    rect = fitz.Rect(blk["bbox"])
                    font_size = blk["size"]
                    bbox_area = rect.width * rect.height

                    color_int = blk["color"]
                    r = ((color_int >> 16) & 0xFF) / 255.0
                    g = ((color_int >> 8) & 0xFF) / 255.0
                    b = (color_int & 0xFF) / 255.0
                    text_color = (r, g, b)

                    inserted = False
                    used_font = None
                    used_size = None

                    # Try progressively smaller sizes with word-wrap
                    for font_name in _LATIN_FONTS:
                        for ratio in (1.0, 0.85, 0.70, 0.55, 0.45):
                            size = font_size * ratio
                            if size < 5:
                                continue
                            result = page.insert_textbox(
                                rect,
                                translation,
                                fontsize=size,
                                fontname=font_name,
                                color=text_color,
                                align=fitz.TEXT_ALIGN_LEFT,
                            )
                            if result >= 0:
                                inserted = True
                                used_font = font_name
                                used_size = round(size, 2)
                                break
                        if inserted:
                            break

                    if inserted:
                        if used_size == round(font_size, 2):
                            status = "ok"
                            page_ok += 1
                        else:
                            status = "shrunk"
                            page_shrunk += 1
                    else:
                        # --- Expand rect rightward toward page margin and retry ---
                        page_w = blk.get("page_width", page.rect.width)
                        right_margin = 30  # pts from right edge
                        expanded_rect = fitz.Rect(
                            rect.x0, rect.y0,
                            max(rect.x1, page_w - right_margin), rect.y1
                        )
                        if expanded_rect.width > rect.width * 1.2:
                            for font_name in _LATIN_FONTS:
                                for ratio in (1.0, 0.85, 0.70, 0.55):
                                    size = font_size * ratio
                                    if size < 5:
                                        continue
                                    result = page.insert_textbox(
                                        expanded_rect,
                                        translation,
                                        fontsize=size,
                                        fontname=font_name,
                                        color=text_color,
                                        align=fitz.TEXT_ALIGN_LEFT,
                                    )
                                    if result >= 0:
                                        inserted = True
                                        used_font = font_name
                                        used_size = round(size, 2)
                                        break
                                if inserted:
                                    break

                        if inserted:
                            status = "expanded"
                            page_shrunk += 1
                        else:
                            # Final fallback: smallest readable size in expanded rect
                            page.insert_textbox(
                                expanded_rect,
                                translation,
                                fontsize=5,
                                fontname=_LATIN_FONTS[0],
                                color=text_color,
                                align=fitz.TEXT_ALIGN_LEFT,
                            )
                            status = "overflow_fallback"
                            used_font = _LATIN_FONTS[0]
                            used_size = 5
                            page_fallback += 1

                    if debug_log_path:
                        insertion_log.append({
                            "page": page_num,
                            "original_text": blk["text"][:80],
                            "translated_text": translation[:80],
                            "bbox": [round(v, 1) for v in blk["bbox"]],
                            "bbox_w": round(rect.width, 1),
                            "bbox_h": round(rect.height, 1),
                            "bbox_area": round(bbox_area, 1),
                            "original_size": round(font_size, 2),
                            "used_font": used_font,
                            "used_size": used_size,
                            "status": status,
                        })

                print(f"  Page {page_num}: {page_ok} ok, {page_shrunk} shrunk, "
                      f"{page_fallback} overflow-fallback")

            doc.save(str(output_path), garbage=4, deflate=True)
            doc.close()

            if debug_log_path:
                debug_log_path.write_text(
                    json.dumps(insertion_log, ensure_ascii=False, indent=2),
                    encoding="utf-8"
                )
                print(f"[Checkpoint 3] Insertion log: {debug_log_path}")

            print(f"Created translated PDF: {output_path}")
            return True

        except Exception as e:
            print(f"Error creating translated PDF: {e}")
            return False


if __name__ == "__main__":
    # Test PDF processing
    processor = PDFProcessor()
    # test_pdf = Config.DOWNLOADS_DIR / "20260101.pdf"
    # if test_pdf.exists():
    #     blocks = processor.extract_text_with_layout(test_pdf)
    #     print(f"Found {len(blocks)} text blocks")
