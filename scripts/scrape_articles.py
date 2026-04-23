# -*- coding: utf-8 -*-
"""
============================================================
LANGKAH 1 — PENGUMPULAN ARTIKEL (SCRAPER)
============================================================
Script untuk mengumpulkan 100 artikel akademis berbahasa
Indonesia (50 linguistik + 50 pendidikan).

Proses:
  1. Mengakses arsip jurnal OJS Indonesia
  2. Mengekstrak URL artikel dan PDF
  3. Mengunduh & ekstrak teks dari PDF menggunakan PyMuPDF
  4. Filter bahasa Indonesia (keyword detection)
  5. Simpan ke: data/corpus_linguistik/*.txt
               data/corpus_pendidikan/*.txt
  6. Simpan metadata ke: hasil/statistik/articles_metadata.json

Dependencies:
  pip install requests beautifulsoup4 PyMuPDF lxml
============================================================
"""

import sys
import io

# Set UTF-8 output untuk Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import os
import re
import json
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
import fitz  # PyMuPDF
import urllib3

urllib3.disable_warnings()

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'id-ID,id;q=0.9,en;q=0.8',
}

# ── Setup paths ─────────────────────────────────────────────
BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
LING_DIR = os.path.join(BASE_DIR, 'data', 'corpus_linguistik')
EDU_DIR = os.path.join(BASE_DIR, 'data', 'corpus_pendidikan')
STATS_DIR = os.path.join(BASE_DIR, 'hasil', 'statistik')

for path in [LING_DIR, EDU_DIR, STATS_DIR]:
    os.makedirs(path, exist_ok=True)


def is_indonesian(text, threshold=10):
    """Check if text is likely in Indonesian using keyword matching."""
    if not text or len(text.strip()) == 0:
        return False
        
    indo_words = {
        'dan', 'yang', 'ini', 'dengan', 'untuk', 'pada', 'dari', 'dalam',
        'adalah', 'bahwa', 'atau', 'ke', 'di', 'oleh', 'akan', 'tidak',
        'juga', 'dapat', 'bisa', 'telah', 'sudah', 'masih', 'sangat',
        'lebih', 'antara', 'sebuah', 'tersebut', 'serta', 'secara',
        'melalui', 'terhadap', 'seperti', 'namun', 'karena', 'sehingga',
        'bahasa', 'kata', 'penelitian', 'hasil', 'metode', 'data'
    }
    
    words = text.lower().split()
    if len(words) < 30:
        return False
    
    count = sum(1 for w in words if w in indo_words)
    return count >= threshold


def extract_text_from_pdf(pdf_content):
    """Extract text from PDF bytes using PyMuPDF."""
    if not pdf_content:
        return ""
        
    try:
        doc = fitz.open(stream=pdf_content, filetype="pdf")
        text = ""
        for page in doc:
            try:
                text += page.get_text()
            except Exception as e:
                # Skip problematic pages
                continue
        doc.close()
        return text.strip()
    except Exception as e:
        return ""


def normalize_article_url(url):
    """Normalize article URL - remove galley ID."""
    match = re.search(r'(/article/view/\d+)/\d+', url)
    if match:
        return url[:url.index(match.group(0)) + len(match.group(1))]
    return url


def get_pdf_url_from_article(article_url, session):
    """Get the PDF download URL from an article page."""
    try:
        resp = session.get(article_url, headers=HEADERS, timeout=30, verify=False)
        if resp.status_code != 200:
            return None, None
        resp.encoding = 'utf-8'
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        # Get title
        title = ''
        h1 = soup.find('h1', class_='page_title') or soup.find('h1')
        if h1:
            title = h1.get_text().strip()
        elif soup.title:
            title = soup.title.string.strip() if soup.title.string else ''
        
        # Find PDF galley link
        pdf_url = None
        
        # Method 1: Look for obj_galley_link with PDF
        for link in soup.find_all('a', class_=re.compile(r'galley|obj_galley')):
            href = link.get('href', '')
            text = link.get_text().strip().lower()
            if 'pdf' in text or 'pdf' in href.lower():
                pdf_url = urljoin(article_url, href)
                break
        
        # Method 2: Look for any PDF link
        if not pdf_url:
            for link in soup.find_all('a'):
                href = link.get('href', '')
                text = link.get_text().strip().lower()
                if ('pdf' in text and '/article/' in href) or ('.pdf' in href.lower()):
                    pdf_url = urljoin(article_url, href)
                    break
        
        # Method 3: Construct PDF URL from article URL
        # Common OJS pattern: /article/view/ID -> /article/download/ID/GALLEY_ID
        # Or: /article/view/ID/GALLEY_ID (where galley ID is usually the PDF galley)
        if not pdf_url:
            # Try to find any link that matches /article/view/ID/SOMETHING
            for link in soup.find_all('a'):
                href = link.get('href', '')
                if re.search(r'/article/view/\d+/\d+', href):
                    pdf_url = urljoin(article_url, href)
                    break
        
        return pdf_url, title
        
    except Exception as e:
        return None, None


def download_pdf_text(pdf_url, session):
    """Download PDF and extract text."""
    try:
        resp = session.get(pdf_url, headers=HEADERS, timeout=60, verify=False, 
                          allow_redirects=True)
        if resp.status_code != 200:
            return None
        
        content_type = resp.headers.get('Content-Type', '')
        
        # If we get HTML instead of PDF, the URL might be a viewer page
        if 'html' in content_type.lower():
            # Try to find the actual PDF download link in the viewer page
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Look for iframe or embed with PDF
            for tag in soup.find_all(['iframe', 'embed', 'object']):
                src = tag.get('src', '') or tag.get('data', '')
                if src and ('pdf' in src.lower() or '/download/' in src):
                    resp2 = session.get(urljoin(pdf_url, src), headers=HEADERS, 
                                       timeout=60, verify=False)
                    if resp2.status_code == 200 and 'pdf' in resp2.headers.get('Content-Type', '').lower():
                        return extract_text_from_pdf(resp2.content)
            
            # Look for download button
            for link in soup.find_all('a'):
                href = link.get('href', '')
                text = link.get_text().strip().lower()
                if 'download' in text or 'unduh' in text:
                    resp2 = session.get(urljoin(pdf_url, href), headers=HEADERS,
                                       timeout=60, verify=False)
                    if resp2.status_code == 200:
                        ct = resp2.headers.get('Content-Type', '')
                        if 'pdf' in ct.lower() or resp2.content[:4] == b'%PDF':
                            return extract_text_from_pdf(resp2.content)
            
            return None
        
        # Check if it's actually a PDF
        if resp.content[:4] == b'%PDF' or 'pdf' in content_type.lower():
            return extract_text_from_pdf(resp.content)
        
        return None
        
    except Exception as e:
        return None


def get_issue_urls(archive_url, session):
    """Get issue URLs from archive page."""
    try:
        resp = session.get(archive_url, headers=HEADERS, timeout=30, verify=False)
        if resp.status_code != 200:
            print(f"  Archive returned {resp.status_code}")
            return []
        resp.encoding = 'utf-8'
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        urls = []
        seen = set()
        for link in soup.find_all('a'):
            href = link.get('href', '')
            if '/issue/view/' in href:
                full = urljoin(archive_url, href)
                if full not in seen:
                    seen.add(full)
                    urls.append(full)
        return urls
    except Exception as e:
        print(f"  Error: {e}")
        return []


def get_article_urls(issue_url, session):
    """Get article URLs from issue page."""
    try:
        resp = session.get(issue_url, headers=HEADERS, timeout=30, verify=False)
        if resp.status_code != 200:
            return []
        resp.encoding = 'utf-8'
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        urls = set()
        for link in soup.find_all('a'):
            href = link.get('href', '')
            if '/article/view/' in href:
                normalized = normalize_article_url(urljoin(issue_url, href))
                urls.add(normalized)
        return list(urls)
    except:
        return []


def collect_articles(journal_name, archive_url, max_articles, session):
    """Collect Indonesian articles from a journal, downloading PDFs."""
    print(f"\n--- {journal_name} ---")
    articles = []
    
    try:
        issues = get_issue_urls(archive_url, session)
    except Exception as e:
        print(f"  ERROR: Failed to get issues: {e}")
        return articles
        
    print(f"  {len(issues)} issues found")
    
    for issue_url in issues[:8]:
        if len(articles) >= max_articles:
            break
        
        try:
            art_urls = get_article_urls(issue_url, session)
        except Exception as e:
            print(f"  WARNING: Error getting articles from issue: {e}")
            continue
            
        print(f"  Issue: {issue_url.split('/')[-1]} -> {len(art_urls)} articles")
        
        for art_url in art_urls:
            if len(articles) >= max_articles:
                break
            
            try:
                if any(a['url'] == art_url for a in articles):
                    continue
                
                # Get PDF URL and title
                pdf_url, title = get_pdf_url_from_article(art_url, session)
                
                if not pdf_url:
                    continue
                
                # Download and extract PDF text
                text = download_pdf_text(pdf_url, session)
                
                if not text or len(text) < 500:
                    print(f"    SKIP (no/short text): {title[:50] if title else 'N/A'}")
                    continue
                
                if not is_indonesian(text):
                    print(f"    SKIP (not Indonesian): {title[:50] if title else 'N/A'}")
                    continue
                
                articles.append({
                    'url': art_url,
                    'journal': journal_name,
                    'title': title or '',
                    'text': text
                })
                print(f"    OK ({len(text)} chars): {title[:55] if title else 'N/A'}")
                time.sleep(0.3)
            except Exception as e:
                print(f"    ERROR: Failed to process article: {e}")
                continue
        
        time.sleep(0.3)
    
    return articles


# ============================================================
# JOURNAL DEFINITIONS - journals known to publish in Indonesian
# ============================================================

LINGUISTICS_JOURNALS = [
    ('Pena Literasi UMJ', 'https://jurnal.umj.ac.id/index.php/penaliterasi/issue/archive'),
    ('Arkhais UNJ', 'https://journal.unj.ac.id/unj/index.php/arkhais/issue/archive'),
    ('Bahastra UAD', 'https://journal.uad.ac.id/index.php/BAHASTRA/issue/archive'),
    ('Diksi UNY', 'https://journal.uny.ac.id/index.php/diksi/issue/archive'),
    ('Gramatika STKIP PGRI', 'https://ejournal.stkip-pgri-sumbar.ac.id/index.php/jurnal-gramatika/issue/archive'),
    ('Pujangga UNAS', 'https://journal.unas.ac.id/pujangga/issue/archive'),
    ('Lingua Rima UNTIRTA', 'https://jurnal.untirta.ac.id/index.php/Lingua/issue/archive'),
    ('Bahtera UAD', 'https://journal.uad.ac.id/index.php/BAHTERA/issue/archive'),
    ('Sasindo UNPAM', 'https://openjournal.unpam.ac.id/index.php/Sasindo/issue/archive'),
    ('Jurnal Sastra Indonesia UNNES', 'https://journal.unnes.ac.id/sju/index.php/jsi/issue/archive'),
    ('Stilistika IKIP Mataram', 'https://e-journal.undikma.ac.id/index.php/stilistika/issue/archive'),
]

EDUCATION_JOURNALS = [
    ('Jurnal Pendidikan UMP', 'https://jurnalnasional.ump.ac.id/index.php/khazanah/issue/archive'),
    ('Pedagogia UMM', 'https://ejournal.umm.ac.id/index.php/jpp/issue/archive'),
    ('Basicedu JRSBI', 'https://jbasic.org/index.php/basicedu/issue/archive'),
    ('Didaktis UIA', 'https://journal.ummat.ac.id/index.php/JDPP/issue/archive'),
    ('Perspektif Ilmu Pendidikan UNJ', 'https://journal.unj.ac.id/unj/index.php/pip/issue/archive'),
    ('Jurnal Pendidikan Agama Islam UIN', 'https://journal.uinsgd.ac.id/index.php/jpai/issue/archive'),
    ('Jurnal Cakrawala Pendas', 'https://jurnal.unma.ac.id/index.php/CP/issue/archive'),
    ('Edukasi IPS UNJ', 'https://journal.unj.ac.id/unj/index.php/edukasi-ips/issue/archive'),
    ('Jurnal Ilmiah Pendidikan Guru SD', 'https://journal.stkipsubang.ac.id/index.php/didaktik/issue/archive'),
    ('Jurnal Pendidikan dan Pembelajaran UNTAN', 'https://jurnal.untan.ac.id/index.php/jpdpb/issue/archive'),
    ('Jurnal Pendidikan Dasar Nusantara', 'https://ojs.unpkediri.ac.id/index.php/pgsd/issue/archive'),
]


def main():
    session = requests.Session()
    session.headers.update(HEADERS)
    
    print("=" * 70)
    print("COLLECTING 100 INDONESIAN ACADEMIC ARTICLES")
    print("50 Linguistik + 50 Pendidikan")
    print("Downloading PDFs and extracting text")
    print("=" * 70)
    
    # === LINGUISTICS ===
    print("\n\n### LINGUISTIK ###")
    ling_articles = []
    for name, url in LINGUISTICS_JOURNALS:
        if len(ling_articles) >= 50:
            break
        remaining = 50 - len(ling_articles)
        try:
            new = collect_articles(name, url, min(remaining, 12), session)
            ling_articles.extend(new)
        except Exception as e:
            print(f"  ERROR: Journal {name} failed: {e}")
        print(f"  >> Total linguistik: {len(ling_articles)}/50")
    
    # === EDUCATION ===
    print("\n\n### PENDIDIKAN ###")
    edu_articles = []
    for name, url in EDUCATION_JOURNALS:
        if len(edu_articles) >= 50:
            break
        remaining = 50 - len(edu_articles)
        try:
            new = collect_articles(name, url, min(remaining, 12), session)
            edu_articles.extend(new)
        except Exception as e:
            print(f"  ERROR: Journal {name} failed: {e}")
        print(f"  >> Total pendidikan: {len(edu_articles)}/50")
    
    # === SAVE FILES ===
    print("\n\n" + "=" * 70)
    print("SAVING FILES")
    print("=" * 70)
    
    # Validate we have some articles
    if len(ling_articles) == 0 and len(edu_articles) == 0:
        print("\n❌ ERROR: No articles were collected!")
        print("   Check internet connection or journal availability")
        return False
    
    try:
        for i, art in enumerate(ling_articles, 1):
            path = os.path.join(LING_DIR, f'ling_{i:03d}.txt')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(f"Judul: {art['title']}\n")
                f.write(f"Sumber: {art['url']}\n")
                f.write(f"Jurnal: {art['journal']}\n")
                f.write(f"{'='*60}\n")
                f.write(art['text'])
            print(f"  ling_{i:03d}.txt ({len(art['text'])} chars)")
        
        for i, art in enumerate(edu_articles, 1):
            path = os.path.join(EDU_DIR, f'edu_{i:03d}.txt')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(f"Judul: {art['title']}\n")
                f.write(f"Sumber: {art['url']}\n")
                f.write(f"Jurnal: {art['journal']}\n")
                f.write(f"{'='*60}\n")
                f.write(art['text'])
            print(f"  edu_{i:03d}.txt ({len(art['text'])} chars)")
        
        # Save metadata
        metadata = {
            'linguistics': [{'id': i+1, 'title': a['title'], 'url': a['url'], 'journal': a['journal'], 'chars': len(a['text'])} for i, a in enumerate(ling_articles)],
            'education': [{'id': i+1, 'title': a['title'], 'url': a['url'], 'journal': a['journal'], 'chars': len(a['text'])} for i, a in enumerate(edu_articles)],
            'total_linguistics': len(ling_articles),
            'total_education': len(edu_articles),
        }
        with open(os.path.join(STATS_DIR, 'articles_metadata.json'), 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"\n❌ ERROR saving files: {e}")
        return False
    
    print(f"\n{'=' * 70}")
    print(f"✅ HASIL AKHIR")
    print(f"{'=' * 70}")
    print(f"Linguistik: {len(ling_articles)} artikel")
    print(f"Pendidikan: {len(edu_articles)} artikel")
    print(f"Total: {len(ling_articles) + len(edu_articles)} artikel")
    
    return True


if __name__ == '__main__':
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
