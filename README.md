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

### Full Pipeline (Download + Translate)

```bash
cd src
python main.py full
```

This will:
1. Download all PDFs from START_DATE to END_DATE
2. Translate each PDF
3. Generate new PDFs with English text

### Download Only

```bash
python main.py download -s 2026-01-01 -e 2026-01-31
```

### Translate Existing PDFs

```bash
# Translate all PDFs in downloads folder
python main.py translate

# Translate a specific PDF
python main.py translate -f ../downloads/20260101.pdf
```

### Custom Date Range

```bash
python main.py full -s 2026-01-01 -e 2026-01-07
```

## How It Works

1. **Download Phase**
   - Logs into SU101 website using Selenium
   - Navigates to each date in the specified range
   - Downloads PDF for each day

2. **Extraction Phase**
   - Extracts text from each PDF using PyMuPDF
   - Preserves layout information (position, font, size)

3. **Translation Phase**
   - Sends Chinese text to Gemini API
   - Uses context-aware prompts for biblical terminology
   - Processes text in batches

4. **Generation Phase**
   - Creates new PDF with translated text
   - Maintains original layout and positioning
   - Preserves fonts and formatting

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
