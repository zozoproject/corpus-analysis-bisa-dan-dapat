# -*- coding: utf-8 -*-
"""
============================================================
LANGKAH 2 — DOWNLOAD PDF ASLI (OPSIONAL)
============================================================
Mengunduh file PDF asli dari setiap artikel yang sudah
dikumpulkan di Langkah 1.

Input:
  hasil/statistik/articles_metadata.json (dari scrape_articles.py)

Output:
  data/pdf_linguistik/ling_001.pdf … ling_050.pdf
  data/pdf_pendidikan/edu_001.pdf  … edu_050.pdf

Catatan:
  Script ini OPSIONAL. Jika tidak ada PDF asli, Langkah 3
  (analysis.py) akan tetap berjalan menggunakan teks yang
  sudah diekstrak di Langkah 1.

Dependencies:
  pip install requests beautifulsoup4 lxml
============================================================
"""

import sys
import io

# Set UTF-8 output untuk Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

import os
import re
import json
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings()

BASE     = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
LING_PDF = os.path.join(BASE, "data", "pdf_linguistik")
EDU_PDF  = os.path.join(BASE, "data", "pdf_pendidikan")
STATS    = os.path.join(BASE, "hasil", "statistik")

os.makedirs(LING_PDF, exist_ok=True)
os.makedirs(EDU_PDF, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}
session = requests.Session()
session.headers.update(HEADERS)


def find_pdf_url(article_url):
    """Find the actual downloadable PDF URL from an article page."""
    try:
        r = session.get(article_url, timeout=30, verify=False)
        if r.status_code != 200:
            return None
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        # Method 1: galley link with PDF text
        for link in soup.find_all("a", class_=re.compile(r"galley|obj_galley")):
            href = link.get("href", "")
            txt  = link.get_text().strip().lower()
            if "pdf" in txt or "pdf" in href.lower():
                # Convert /view/ to /download/ for direct download
                full = urljoin(article_url, href)
                dl   = full.replace("/view/", "/download/")
                return dl

        # Method 2: any link to /article/view/ID/GALLEY_ID
        for link in soup.find_all("a"):
            href = link.get("href", "")
            if re.search(r"/article/view/\d+/\d+", href):
                full = urljoin(article_url, href)
                dl   = full.replace("/view/", "/download/")
                return dl

        return None
    except Exception:
        return None


def download_pdf(pdf_url, save_path):
    """Download a PDF file."""
    try:
        r = session.get(pdf_url, timeout=60, verify=False, allow_redirects=True)
        if r.status_code != 200:
            return False

        # Check it's actually a PDF
        ct = r.headers.get("Content-Type", "")
        if r.content[:4] == b"%PDF" or "pdf" in ct.lower():
            with open(save_path, "wb") as f:
                f.write(r.content)
            return True
        return False
    except Exception:
        return False


def main():
    """Main function to download all PDFs."""
    try:
        meta_path = os.path.join(STATS, "articles_metadata.json")
        
        # Check if metadata file exists
        if not os.path.exists(meta_path):
            print(f"\n❌ ERROR: Metadata file not found: {meta_path}")
            print(f"   Please run scrape_articles.py first")
            return False
        
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception as e:
        print(f"\n❌ ERROR reading metadata: {e}")
        return False

    print("=" * 65)
    print("  DOWNLOAD PDF ASLI — 100 ARTIKEL")
    print("=" * 65)

    all_ok = 0
    all_skip = 0
    all_fail = 0

    for category, out_dir, prefix in [
        ("linguistics",  LING_PDF, "ling"),
        ("education",    EDU_PDF,  "edu"),
    ]:
        articles = meta.get(category, [])
        print(f"\n  --- {category.upper()} ({len(articles)} artikel) ---")

        ok = skip = fail = 0
        for art in articles:
            try:
                idx      = art["id"]
                url      = art["url"]
                filename = f"{prefix}_{idx:03d}.pdf"
                filepath = os.path.join(out_dir, filename)

                # Skip if already downloaded
                if os.path.exists(filepath) and os.path.getsize(filepath) > 1000:
                    skip += 1
                    continue

                pdf_url = find_pdf_url(url)
                if not pdf_url:
                    print(f"    FAIL (no PDF link): {filename} — {url}")
                    fail += 1
                    continue

                success = download_pdf(pdf_url, filepath)
                if success:
                    size_kb = os.path.getsize(filepath) / 1024
                    print(f"    OK   {filename}  ({size_kb:.0f} KB)")
                    ok += 1
                else:
                    print(f"    FAIL (download):   {filename}")
                    fail += 1

                time.sleep(0.3)
            except Exception as e:
                print(f"    ERROR: {filename}: {e}")
                fail += 1
                continue

        print(f"    Downloaded: {ok}  Skipped: {skip}  Failed: {fail}")
        all_ok += ok
        all_skip += skip
        all_fail += fail

    print(f"\n{'=' * 65}")
    print("  SELESAI")
    print(f"{'=' * 65}")
    print(f"  Total Downloaded: {all_ok}")
    print(f"  Total Skipped:    {all_skip}")
    print(f"  Total Failed:     {all_fail}")
    print(f"  PDF Linguistik → {LING_PDF}")
    print(f"  PDF Pendidikan → {EDU_PDF}")
    
    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Script interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
