#!/usr/bin/env python3
import os
import sys
import gc
import re
from pathlib import Path

# Set ALL environment variables before any imports
os.environ["PDFTEXT_WORKERS"] = "0"
os.environ["PDFTEXT_DISABLE_MULTIPROCESSING"] = "1"
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"
os.environ["NUMEXPR_NUM_THREADS"] = "2"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "max_split_size_mb:32"

# Apply monkey patch to disable multiprocessing in pdftext BEFORE importing marker
import pdftext.extraction

def _get_pages_single_threaded(pdf_path, page_range=None, flatten_pdf=False, quote_loosebox=True, workers=None):
    """Single-threaded version of _get_pages that avoids multiprocessing"""
    from pdftext.extraction import _load_pdf, get_pages
    
    pdf_doc = _load_pdf(pdf_path, flatten_pdf)
    
    if page_range is None:
        page_range = range(len(pdf_doc))
    
    # Always use single-threaded path
    pages = get_pages(pdf_doc, page_range, flatten_pdf, quote_loosebox)
    pdf_doc.close()
    return pages

# Apply the monkey patch
pdftext.extraction._get_pages = _get_pages_single_threaded

# Now import marker modules
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

# -----------------------
# Config
# -----------------------
PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

START_INDEX = 1
BATCH_SIZE = 1

print("🔧 Initializing converter...")
CONVERTER = PdfConverter(create_model_dict())
print("✅ Converter initialized")

def pdf_to_text(pdf_path: Path) -> str:
    rendered = CONVERTER(str(pdf_path))
    text, _, _ = text_from_rendered(rendered)
    return text

# -----------------------
# Resume logic - check existing files
# -----------------------
existing = list(OUT_DIR.glob("file_*_committe.txt"))
pat = re.compile(r"file_(\d+)_committe\.txt$")

max_done = START_INDEX - 1
for p in existing:
    m = pat.search(p.name)
    if m:
        max_done = max(max_done, int(m.group(1)))

next_index = max_done + 1

print(f"📄 Already processed: {max_done} files")
print(f"🔄 Continuing from: {next_index}")

# -----------------------
# Collect PDFs (RECURSIVE)
# -----------------------
pdfs = sorted(
    p for p in PDF_DIR.rglob("*")
    if p.is_file() and p.suffix.lower() == ".pdf"
)

start_pos = next_index - START_INDEX

print(f"📂 Total PDFs found: {len(pdfs)}")

if start_pos >= len(pdfs):
    print("🎉 All PDFs already processed.")
else:
    batch_pdfs = pdfs[start_pos:start_pos + BATCH_SIZE]
    print(f"📦 Processing {len(batch_pdfs)} PDFs (files {next_index} to {next_index + len(batch_pdfs) - 1})")

    idx = next_index
    for pdf_path in batch_pdfs:
        out_path = OUT_DIR / f"file_{idx}_committe.txt"

        if out_path.exists() and out_path.stat().st_size > 0:
            print(f"⏭️  Skipping {idx} (already exists): {pdf_path.name}")
            idx += 1
            continue

        try:
            print(f"🔄 Processing {idx}/{len(pdfs)}: {pdf_path.name}")
            text = pdf_to_text(pdf_path)
            out_path.write_text(text, encoding="utf-8")
            print(f"✅ Saved: file_{idx}_committe.txt")
        except Exception as e:
            print(f"❌ Failed {idx}: {pdf_path.name} → {e}")

        if idx % 10 == 0:
            print(f"� Progress: {idx} files processed")

        # Aggressive cleanup for memory management
        if 'text' in locals():
            del text
        gc.collect()
        gc.collect()
        idx += 1

    print(f"✅ Batch completed. Processed up to file {idx - 1}")
    print(f"📁 Check results in: {OUT_DIR}")
