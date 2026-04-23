# -*- coding: utf-8 -*-
"""
============================================================
MAIN ORCHESTRATOR — Jalankan Semua Langkah Analisis
============================================================
Script utama untuk menjalankan seluruh workflow analisis
korpus akademis Indonesia secara berurutan:

  1. scrape_articles.py    — Kumpulkan 100 artikel
  2. download_pdfs.py      — (Opsional) Download PDF asli
  3. analysis.py           — Analisis & visualisasi

Usage:
  python scripts/run_all.py                # Jalankan semua
  python scripts/run_all.py --skip-download  # Skip PDF download
  python scripts/run_all.py --help          # Lihat bantuan

============================================================
"""

import sys
import os
import time
import argparse
from pathlib import Path

# Get the base directory (parent of scripts/)
BASE_DIR = Path(__file__).parent.parent.absolute()


def print_header(text):
    """Print formatted header."""
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}\n")


def print_section(text):
    """Print formatted section."""
    print(f"\n{'─'*70}")
    print(f"  {text}")
    print(f"{'─'*70}\n")


def run_script(script_name, description):
    """Run a Python script and handle errors."""
    script_path = BASE_DIR / "scripts" / f"{script_name}.py"
    
    print_section(description)
    print(f"Running: {script_path}\n")
    
    try:
        # Import dan jalankan script
        import subprocess
        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(BASE_DIR),
            capture_output=False
        )
        
        if result.returncode != 0:
            print(f"\n❌ Error running {script_name}.py (exit code: {result.returncode})")
            return False
        
        print(f"\n✅ {script_name}.py completed successfully")
        time.sleep(1)  # Brief pause between scripts
        return True
        
    except Exception as e:
        print(f"\n❌ Error running {script_name}.py: {e}")
        return False


def verify_dependencies():
    """Check if required packages are installed."""
    required = {
        'requests': 'requests',
        'bs4': 'beautifulsoup4',
        'fitz': 'PyMuPDF',
        'matplotlib': 'matplotlib',
        'numpy': 'numpy',
    }
    
    missing = []
    for module, package in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing dependencies: {', '.join(missing)}")
        print(f"\nInstall with:")
        print(f"  pip install {' '.join(missing)}\n")
        return False
    
    return True


def check_input_files():
    """Check if input files exist for each step."""
    print_section("Verifying Input Files")
    
    # Step 2 needs metadata from step 1
    metadata_file = BASE_DIR / "hasil" / "statistik" / "articles_metadata.json"
    corpus_ling = list((BASE_DIR / "data" / "corpus_linguistik").glob("ling_*.txt"))
    corpus_edu = list((BASE_DIR / "data" / "corpus_pendidikan").glob("edu_*.txt"))
    
    print(f"Corpus linguistik files: {len(corpus_ling)}/50")
    print(f"Corpus pendidikan files: {len(corpus_edu)}/50")
    print(f"Metadata file exists: {metadata_file.exists()}")
    
    if len(corpus_ling) > 0 and len(corpus_edu) > 0:
        print("\n✅ Input files ready for analysis step")
        return True
    else:
        print("\n⚠️  Step 1 (scraping) hasn't completed yet")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Run all steps of Indonesian academic corpus analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_all.py                # Run all 3 steps
  python scripts/run_all.py --skip-download  # Skip PDF download
  python scripts/run_all.py --analyse-only   # Run only analysis
        """
    )
    
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip step 2 (PDF download) - faster for testing"
    )
    parser.add_argument(
        "--analyse-only",
        action="store_true",
        help="Run only step 3 (analysis) - requires corpus files from step 1"
    )
    parser.add_argument(
        "--check-deps",
        action="store_true",
        help="Check dependencies and exit"
    )
    
    args = parser.parse_args()
    
    # Verify dependencies
    print_header("INDONESIAN ACADEMIC CORPUS ANALYSIS")
    print("Checking dependencies...")
    
    if not verify_dependencies():
        return 1
    
    if args.check_deps:
        print("\n✅ All dependencies installed")
        return 0
    
    start_time = time.time()
    failed_steps = []
    
    # Step 1: Scraping
    if not args.analyse_only:
        if not run_script("scrape_articles", "STEP 1/3 — COLLECTING ARTICLES"):
            failed_steps.append("scrape_articles")
    
    # Step 2: PDF Download (optional)
    if not args.analyse_only and not args.skip_download:
        if not run_script("download_pdfs", "STEP 2/3 — DOWNLOADING PDFS (OPTIONAL)"):
            print("\n⚠️  PDF download failed, but continuing with analysis...")
            # Don't fail here - analysis can work without PDFs
    
    # Verify input files before analysis
    if not args.analyse_only:
        check_input_files()
    
    # Step 3: Analysis
    if not run_script("analysis", "STEP 3/3 — ANALYSIS & VISUALISATION"):
        failed_steps.append("analysis")
    
    # Summary
    elapsed = time.time() - start_time
    print_header("SUMMARY")
    
    if not failed_steps:
        print(f"✅ All steps completed successfully in {elapsed/60:.1f} minutes")
        print(f"\nOutput locations:")
        print(f"  • Corpus texts:    {BASE_DIR / 'data' / 'corpus_linguistik'}")
        print(f"  • Analysis results: {BASE_DIR / 'hasil' / 'statistik' / 'analysis_results.json'}")
        print(f"  • Visualizations:   {BASE_DIR / 'hasil' / 'visualisasi'}")
        return 0
    else:
        print(f"❌ {len(failed_steps)} step(s) failed:")
        for step in failed_steps:
            print(f"  • {step}")
        print(f"\nElapsed time: {elapsed/60:.1f} minutes")
        return 1


if __name__ == "__main__":
    sys.exit(main())
