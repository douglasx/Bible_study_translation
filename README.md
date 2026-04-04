# Bible Study Translation Tool

Automated tool to download Chinese Bible study materials from SU101 and translate them to English while preserving the original PDF format.

## Features

✅ **Automated Download** - Downloads daily Bible study PDFs from SU101 website  
✅ **AI Translation** - Translates Chinese to English using Claude API (Gemini as fallback)  
✅ **Format Preservation** - In-place PDF text replacement preserving layout, images, and borders  
✅ **Batch Processing** - Translate all existing PDFs or download + translate a date range  
✅ **Garbled Text Handling** - Automatically skips non-translatable font-artifact blocks

## Project Structure

```
Bible_study_translation/
├── translate_all.py            # Translate all PDFs in downloads/
├── download_and_translate.py   # Download + translate a date range
├── src/
│   ├── __init__.py
│   ├── config.py               # Configuration management
│   ├── downloader.py           # HTTP-based PDF download from SU101
│   ├── pdf_processor.py        # PDF text extraction and in-place replacement
│   ├── translator.py           # Claude / Gemini translation backends
│   └── main.py                 # Core pipeline and CLI
├── downloads/                  # Downloaded original PDFs
├── translated/                 # Translated English PDFs
├── output/                     # Debug checkpoint files
├── requirements.txt
├── .env.example
└── README.md
```

## Setup Instructions

### Prerequisites
- Python 3.8 or higher
- Anthropic API key (Claude) — primary translation engine
- Google Gemini API key (optional fallback)

### Installation

1. **Navigate to project directory**
   ```bash
   cd /Users/zeliangxu/walk_in_light/Bible_study_translation
   ```

2. **Create and activate virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On macOS/Linux
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and add your credentials:
   - `SU101_USERNAME`: Your SU101 username
   - `SU101_PASSWORD`: Your SU101 password
   - `ANTHROPIC_API_KEY`: Your Anthropic API key (required for Claude translation)
   - `ANTHROPIC_MODEL`: Claude model to use (default: `claude-opus-4-6`)
   - `GEMINI_API_KEY`: Google Gemini API key (optional, for fallback/hybrid mode)
   - `START_DATE`: Start date for downloads (default: 2026-01-01)
   - `END_DATE`: End date for downloads (default: 2026-03-31)

## Usage

### Quick Start

```bash
cd /Users/zeliangxu/walk_in_light/Bible_study_translation
source venv/bin/activate
```

---

### Use Case 1: Translate All Existing PDFs

If you already have PDFs in the `downloads/` folder and just want to translate them:

```bash
python translate_all.py
```

Options:
```bash
# Use a different translation backend
python translate_all.py -t gemini
python translate_all.py -t hybrid          # Claude primary, Gemini fallback

# Enable debug checkpoints (writes JSON files to output/)
python translate_all.py --debug
```

- Scans `downloads/` for all `*.pdf` files
- Skips any PDF that already has a `translated_*.pdf` in `translated/`
- Safe to re-run — only translates what's new

# translate single file
python src/main.py translate -f downloads/20260501.pdf
---

### Use Case 2: Download + Translate a Date Range

Download PDFs from SU101 for a date range and translate them in one go:

```bash
python download_and_translate.py -s 2026-01-01 -e 2026-01-31
```

Options:
```bash
# Use default dates from .env
python download_and_translate.py

# Specify dates and translator
python download_and_translate.py -s 2026-02-01 -e 2026-02-28 -t gemini

# With debug output
python download_and_translate.py -s 2026-01-01 -e 2026-01-07 --debug
```

- **Phase 1** downloads PDFs into `downloads/` (skips already-downloaded files)
- **Phase 2** translates each downloaded PDF into `translated/` (skips already-translated files)
- Uses human-like request pacing with session rotation to avoid rate limiting

---

### Advanced: Direct CLI

The underlying `src/main.py` CLI is still available for finer control:

```bash
# Download only
python src/main.py download -s 2026-01-01 -e 2026-01-05

# Translate a specific PDF
python src/main.py translate -f downloads/20260101.pdf

# Translate all downloaded PDFs
python src/main.py translate

# Full pipeline (download + translate)
python src/main.py full -s 2026-01-01 -e 2026-01-07

# Choose translator backend
python src/main.py translate -f downloads/20260101.pdf -t gemini

# Enable debug checkpoints
python src/main.py translate -f downloads/20260101.pdf --debug
```

---

### File Organisation

```
downloads/
├── 20260101.pdf          # Original Chinese PDF
├── 20260103.pdf
├── 20260107.pdf
└── ...

translated/
├── translated_20260101.pdf   # English translation
├── translated_20260103.pdf
└── ...

output/                       # Only when --debug is used
├── 20260101_cp1_blocks.json       # Extracted text blocks
├── 20260101_cp2_translations.json # Original → translated pairs
└── 20260101_cp3_insertions.json   # PDF insertion results
```

### How It Works

1. **Download Phase**
   - Builds direct PDF URLs based on date and quarter (e.g., `2026q1`)
   - Downloads PDFs via HTTP with session rotation and anti-detection
   - Automatically renames to `YYYYMMDD.pdf` format
   - Gracefully handles missing dates (not all dates have materials)

2. **Translation Phase**
   - Extracts text blocks from the PDF using PyMuPDF (block-level grouping)
   - Skips garbled font-artifact blocks automatically (no CJK/Latin content)
   - Sends text to Claude API for devotional-quality English translation
   - Falls back to Gemini if configured in hybrid mode

3. **PDF Generation**
   - Redacts original Chinese text in-place (preserves images, backgrounds, borders)
   - Inserts English translation into the same bounding boxes
   - Shrinks font progressively if text overflows (1.0x → 0.85x → 0.70x → 0.55x → 0.45x)
   - Expands bounding box rightward to page margin as a last resort

## Configuration

### Translation Prompt

The translation prompt is a comprehensive "Canonical English Devotional Generation Specification" defined in `src/translator.py`. It instructs Claude to:
- Use the World English Bible (WEB) for Scripture quotations
- Produce zero Chinese characters in output
- Follow a structured 3-point devotional format

### PDF Layout Settings

Modify `src/pdf_processor.py` to adjust:
- Font shrink ratios (`_SHRINK_RATIOS`)
- Fallback fonts (`_LATIN_FONTS`)
- Page margin for overflow expansion (default: 30pt)

## Troubleshooting

**Translation errors**: Verify your `ANTHROPIC_API_KEY` in `.env`. Check API quota at [Anthropic Console](https://console.anthropic.com/).

**Download doesn't work**: The SU101 website structure may have changed. Check the URL pattern in `src/downloader.py`.

**PDF format issues**: Enable `--debug` and inspect the checkpoint JSON files in `output/` to diagnose which blocks are overflowing or missing.

**Missing text in output**: Run with `--debug` and check `*_cp3_insertions.json` for `overflow-fallback` entries. These blocks may need wider bounding boxes.

## Important Notes

- **Copyright**: This tool is for personal use only. Respect the copyright of the original materials.
- **API Costs**: Claude API usage is metered. Monitor your usage at the [Anthropic Console](https://console.anthropic.com/).
- **Website Changes**: If the SU101 website structure changes, update the URL pattern in `src/downloader.py`.
