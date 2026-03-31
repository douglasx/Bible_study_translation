"""Module for downloading Bible study PDFs from SU101 website.

Uses a persistent requests session with anti-detection measures:
- Rotating user-agents
- Randomized human-like delays
- Proper referrer chains
- Exponential backoff retries
- Session cookie persistence
"""

import time
import random
from pathlib import Path
from datetime import datetime, timedelta

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import Config

# Modern user-agents to rotate through
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]


def _human_delay(min_sec=3, max_sec=8):
    """Sleep for a random human-like duration."""
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)
    return delay


class SU101Downloader:
    """Download daily Bible study materials from SU101."""

    def __init__(self):
        self.config = Config
        self.session = None
        self._download_count = 0  # track downloads in this session

    # ------------------------------------------------------------------ #
    #  Session management
    # ------------------------------------------------------------------ #
    def _create_session(self):
        """Create a requests session with retry strategy and browser-like headers."""
        self.session = requests.Session()

        # Retry on transient errors (but NOT on 403/429 — we handle those ourselves)
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        ua = random.choice(USER_AGENTS)
        self.session.headers.update({
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,"
                      "image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
        })
        print(f"  🌐 Session created  UA: {ua[:60]}…")

    def _warm_up_session(self):
        """Visit the homepage first to get cookies and look like a real browser."""
        if self.session is None:
            self._create_session()

        print("  🏠 Visiting homepage to warm up session…")
        resp = self.session.get(
            self.config.SU101_BASE_URL,
            timeout=30,
        )
        resp.raise_for_status()
        print(f"  🏠 Homepage OK (status {resp.status_code}, "
              f"cookies: {len(self.session.cookies)})")
        _human_delay(2, 5)

    def _maybe_rotate_session(self):
        """Rotate session + user-agent every 8-15 downloads to avoid fingerprinting."""
        rotate_threshold = random.randint(8, 15)
        if self._download_count > 0 and self._download_count % rotate_threshold == 0:
            print("\n  🔄 Rotating session (new UA + cookies)…")
            self.session = None
            self._warm_up_session()

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _get_quarter_from_date(date: datetime) -> str:
        quarter = (date.month - 1) // 3 + 1
        return f"q{quarter}"

    def _build_pdf_url(self, date: datetime) -> str:
        year = date.year
        month = date.strftime("%m")
        day = date.strftime("%d")
        quarter = self._get_quarter_from_date(date)
        return (
            f"{self.config.SU101_BASE_URL}/su101/{year}{quarter}/big5/"
            f"{month}{day}.pdf"
        )

    # ------------------------------------------------------------------ #
    #  Single-date download
    # ------------------------------------------------------------------ #
    def download_pdf_for_date(self, date: datetime, max_retries: int = 3) -> Path:
        """Download a single PDF with retries and exponential backoff."""
        filename = f"{date.strftime('%Y%m%d')}.pdf"
        filepath = self.config.DOWNLOADS_DIR / filename

        # Skip already-downloaded files
        if filepath.exists() and filepath.stat().st_size > 10000:
            print(f"  ✅ Already exists: {filename} ({filepath.stat().st_size} bytes)")
            return filepath

        pdf_url = self._build_pdf_url(date)
        print(f"  📄 Downloading: {filename}")
        print(f"  🔗 {pdf_url}")

        # Ensure we have a live session
        if self.session is None:
            self._warm_up_session()

        self._maybe_rotate_session()

        # Set referrer to the quarter index page (looks natural)
        quarter = self._get_quarter_from_date(date)
        referer = f"{self.config.SU101_BASE_URL}/su101/{date.year}{quarter}/"

        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                _human_delay(2, 5)

                resp = self.session.get(
                    pdf_url,
                    headers={"Referer": referer},
                    stream=True,
                    timeout=120,
                )

                if resp.status_code == 403:
                    backoff = 60 * attempt + random.uniform(10, 30)
                    print(f"  ⚠️  403 Forbidden (attempt {attempt}/{max_retries}). "
                          f"Backing off {backoff:.0f}s…")
                    time.sleep(backoff)
                    # Force session rotation on 403
                    self.session = None
                    self._warm_up_session()
                    continue

                if resp.status_code == 429:
                    backoff = 120 * attempt + random.uniform(20, 60)
                    print(f"  ⚠️  429 Rate-limited (attempt {attempt}/{max_retries}). "
                          f"Backing off {backoff:.0f}s…")
                    time.sleep(backoff)
                    continue

                resp.raise_for_status()

                # Stream-write the PDF
                total = int(resp.headers.get("Content-Length", 0))
                downloaded = 0
                with open(filepath, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)

                if downloaded < 10000:
                    filepath.unlink(missing_ok=True)
                    raise Exception(
                        f"File too small ({downloaded} bytes) — likely blocked"
                    )

                self._download_count += 1
                print(f"  ✅ Saved {filename} ({downloaded:,} bytes)")
                return filepath

            except requests.RequestException as exc:
                last_error = exc
                backoff = 30 * attempt + random.uniform(5, 15)
                print(f"  ⚠️  Network error (attempt {attempt}/{max_retries}): {exc}")
                print(f"      Retrying in {backoff:.0f}s…")
                time.sleep(backoff)
                # Recreate session on network errors
                self.session = None
                self._warm_up_session()

        raise Exception(
            f"Failed after {max_retries} attempts for {filename}: {last_error}"
        )

    # ------------------------------------------------------------------ #
    #  Batch download
    # ------------------------------------------------------------------ #
    def download_date_range(self, start_date: str, end_date: str):
        """Download PDFs for a range of dates with human-like pacing."""
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        total_days = (end - start).days + 1

        print(f"\n{'='*60}")
        print(f"📥 SU101 Downloader — Stealth Mode")
        print(f"{'='*60}")
        print(f"Date range : {start_date} → {end_date}")
        print(f"Total days : {total_days}")
        print(f"Save to    : {self.config.DOWNLOADS_DIR}")
        print(f"{'='*60}\n")

        # Warm up with homepage visit
        self._warm_up_session()

        current_date = start
        downloaded_count = 0
        skipped_count = 0
        failed_dates = []

        while current_date <= end:
            idx = (current_date - start).days + 1
            print(f"\n[{idx}/{total_days}] {current_date.strftime('%Y-%m-%d')}…")

            try:
                pdf_path = self.download_pdf_for_date(current_date)
                if pdf_path and pdf_path.exists():
                    if pdf_path.stat().st_size > 10000:
                        downloaded_count += 1
                    else:
                        failed_dates.append(current_date.strftime("%Y-%m-%d"))
                else:
                    failed_dates.append(current_date.strftime("%Y-%m-%d"))
            except Exception as e:
                failed_dates.append(current_date.strftime("%Y-%m-%d"))
                print(f"  ❌ {e}")

            current_date += timedelta(days=1)

            # Human-like variable wait between downloads
            if current_date <= end:
                # Short pause most of the time, occasional longer break
                if random.random() < 0.15:
                    wait = random.uniform(60, 180)  # occasional 1-3 min break
                    print(f"\n  ☕ Taking a longer break ({wait:.0f}s)…")
                else:
                    wait = random.uniform(10, 45)  # normal 10-45s gap
                    print(f"\n  ⏸️  Waiting {wait:.0f}s…")
                time.sleep(wait)

        print(f"\n{'='*60}")
        print(f"📊 Download Summary")
        print(f"{'='*60}")
        print(f"✅ Downloaded : {downloaded_count}")
        print(f"❌ Failed     : {len(failed_dates)}")

        if failed_dates:
            print("Failed dates:")
            for d in failed_dates:
                print(f"  - {d}")

        print(f"\nFiles in: {self.config.DOWNLOADS_DIR}")

    def close(self):
        """Close the session."""
        if self.session:
            self.session.close()
            self.session = None


if __name__ == "__main__":
    Config.validate()
    downloader = SU101Downloader()
    try:
        downloader.download_date_range(
            Config.START_DATE,
            Config.END_DATE,
        )
    finally:
        downloader.close()
