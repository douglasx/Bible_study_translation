# Bible Study Translation Tool

Automated tool to download Chinese Bible study materials from SU101 and translate them to English while preserving the original PDF format.

## Features

✅ **Automated Download** - Downloads daily Bible study PDFs from SU101 website with authentication
✅ **AI Translation** - Translates Chinese to English using Google Gemini API
✅ **Format Preservation** - Maintains original PDF layout and formatting
✅ **Batch Processing** - Process date ranges automatically

## Project Structure

```
Bible_study_translation/
├── src/
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── downloader.py       # Web scraping and PDF download
│   ├── pdf_processor.py    # PDF text extraction and generation
│   ├── translator.py       # Translation using Gemini API
│   └── main.py             # Main application
├── downloads/              # Downloaded original PDFs
├── translated/             # Translated English PDFs
├── requirements.txt
├── .env.example
└── README.md
```

## Setup Instructions

### Prerequisites
- Python 3.8 or higher
- Chrome browser (for Selenium)
- SU101 website account
- Google Gemini API key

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
   - `GEMINI_API_KEY`: Your Google Gemini API key ([Get it here](https://makersuite.google.com/app/apikey))
   - `START_DATE`: Start date for downloads (default: 2026-01-01)
   - `END_DATE`: End date for downloads (default: 2026-03-31)

## Usage

### Quick Start

Before using the tool, activate the virtual environment:

```bash
cd /Users/zeliangxu/walk_in_light/Bible_study_translation
source venv/bin/activate
```

### Download PDFs (Primary Use)

Download Bible study materials for a date range:

```bash
# Download PDFs for a specific date range
python src/main.py download -s 2026-01-01 -e 2026-01-31

# Download just a few days
python src/main.py download -s 2026-01-01 -e 2026-01-05
```

**Example Output:**
```
============================================================
📥 SU101 Downloader - One-at-a-time Mode
============================================================
Date range: 2026-01-01 to 2026-01-05
Total days: 5
Download directory: .../downloads

⚠️  This will take approximately 0.5 hours
   (30 sec wait per download)
============================================================

[1/5] Processing 2026-01-01...
📄 Attempting download: 20260101.pdf
✅ Downloaded successfully: 20260101.pdf (3776921 bytes)

[2/5] Processing 2026-01-02...
⏱️  No PDF file detected (file may not exist for this date)
...
```

Downloaded files are automatically renamed to `YYYYMMDD.pdf` format and saved in the `downloads/` folder.

**Notes:**
- Not all dates may have available materials (some will fail, which is normal)
- Each PDF download has a **30-second timeout** (if not downloaded within 30 seconds, it's skipped)
- Downloads run sequentially with browser restart between each file
- The tool handles missing files gracefully and reports them in the summary
- Downloads proceed without requiring login (direct URL access)
- Downloaded files are cached - running the same date range again will skip existing files

### Download Options

```bash
# Using default dates from .env (2026-01-01 to 2026-03-31)
python src/main.py download

# Specify custom date range
python src/main.py download -s 2026-01-15 -e 2026-01-20

# Short date format also works
python src/main.py download -s 2026-01-01 -e 2026-02-28
```

### Translation (Currently Disabled)

Translation functionality is currently disabled. To use it in the future, you'll need to:

1. Add an API key to `.env`:
   ```bash
   GEMINI_API_KEY=your_key_here
   # or
   BABELDOC_API_KEY=your_key_here
   ```

2. Re-enable translation modules in the code

For now, focus on downloading the PDFs first.

### Testing

Test the downloader with a single PDF:

```bash
python test_direct_download.py
```

This will download 2 test PDFs (2026-01-01 and 2026-01-04) without requiring login credentials.

### File Organization

After downloading, your folder structure looks like:

```
downloads/
├── 20260101.pdf    # Downloaded 2026-01-01
├── 20260103.pdf    # Downloaded 2026-01-03
├── 20260104.pdf    # Downloaded 2026-01-04
└── ...

translated/        # (For future translation output)
└── (empty for now)
```

## Usage Tips

1. **Check Download Progress**: Open the `downloads/` folder to see completed downloads in real-time

2. **Resume Downloads**: The tool only downloads new files. Running it again with the same date range is safe

3. **Handle Missing Dates**: If a date fails, it may not have materials available on SU101. Check the website manually

4. **Background Execution**: Run downloads in the background:
   ```bash
   nohup python src/main.py download -s 2026-01-01 -e 2026-12-31 > download.log 2>&1 &
   ```

5. **Monitor Downloads**: Check the log file:
   ```bash
   tail -f download.log
   ```

## Full Pipeline (Download + Translate)

```bash
# Download PDFs for a specific date range
python src/main.py download -s 2026-01-01 -e 2026-01-31

# Translate existing PDFs
python src/main.py translate

# Or do both at once (when translation is enabled)
python src/main.py full -s 2026-01-01 -e 2026-01-07
```

### Translate Existing PDFs

When translation is enabled, translate downloaded PDFs:

```bash
# Translate all PDFs in downloads folder
python src/main.py translate

# Translate a specific PDF
python src/main.py translate -f downloads/20260101.pdf
```

### How It Works

1. **Download Phase**
   - Builds direct PDF URLs based on date and quarter (e.g., `2026q1`)
   - **Handles encoding variations**: Automatically tries both `big5` (traditional Chinese) and `gb` (simplified Chinese) encodings
   - Downloads PDFs directly to `downloads/` folder
   - Automatically renames to `YYYYMMDD.pdf` format
   - No login required (direct URL access)
   - Gracefully handles missing dates (some dates may not have materials available)

2. **Translation Phase** (when enabled)
   - Extracts text from each PDF
   - Sends to translation API
   - Generates new English PDFs
   - Saves to `translated/` folder

### URL Pattern Details

The downloader constructs URLs in the following format:
```
https://www.su101.net/su101/{YEAR}q{QUARTER}/{ENCODING}/{MONTH}月{DAY}日.pdf
```

**Examples:**
- `https://www.su101.net/su101/2026q1/big5/01月07日.pdf` (January 7, 2026 - big5)
- `https://www.su101.net/su101/2026q1/gb/01月01日.pdf` (January 1, 2026 - gb)

The tool automatically tries both `big5` and `gb` encodings for each date since the website uses different encodings for different days.



## Configuration

### Adjusting Translation Quality

Edit the prompt in `src/translator.py` to customize translation style:

```python
prompt = f"""Translate the following Chinese text to English. 
This is Bible study material, so please:
1. Use accurate biblical terminology
2. Maintain the tone and style appropriate for Bible study
...
"""
```

### PDF Layout Settings

Modify `src/pdf_processor.py` to adjust:
- Font sizes
- Text positioning
- Page dimensions

## Troubleshooting

**Login fails**: Check your SU101 credentials in `.env`. The website structure may have changed.

**Download doesn't work**: Inspect the website HTML to verify the date link format and PDF button selectors.

**Translation errors**: Verify your Gemini API key and check your API quota.

**PDF format issues**: Some complex PDFs may not preserve formatting perfectly. You may need to adjust the PDF generation logic.

**Chrome driver issues**: Run `pip install --upgrade webdriver-manager` to update Chrome driver.

## Important Notes

⚠️ **Copyright**: This tool is for personal use only. Respect the copyright of the original materials.

⚠️ **API Costs**: Google Gemini API may have usage limits. Monitor your usage at the [Google AI Studio](https://makersuite.google.com/).

⚠️ **Website Changes**: If the SU101 website structure changes, you'll need to update the selectors in `downloader.py`.

## Next Steps

- [ ] Add support for Immersive Translate API integration
- [ ] Improve PDF layout preservation for complex documents
- [ ] Add progress indicators for long-running operations
- [ ] Support for other Bible study websites
- [ ] GUI interface for easier use
