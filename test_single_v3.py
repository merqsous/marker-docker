#!/usr/bin/env python3
import os
import sys

# Set ALL environment variables before any imports
os.environ["PDFTEXT_WORKERS"] = "0"
os.environ["PDFTEXT_DISABLE_MULTIPROCESSING"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "max_split_size_mb:512"

print("🔧 Monkey patching pdftext to disable multiprocessing...")

# Monkey patch the problematic function before importing pdftext
def _get_pages_no_multiprocessing(pdf_path, page_range=None, workers=0, flatten_pdf=False, quote_loosebox=False):
    """Single-threaded version of _get_pages"""
    from pdftext.extraction import _get_page_range
    import itertools
    
    if page_range is None:
        from pdftext.extraction import _get_page_count
        page_range = list(range(1, _get_page_count(pdf_path) + 1))
    
    # Process pages one by one instead of using multiprocessing
    pages = []
    for page_num in page_range:
        try:
            page = _get_page_range([page_num], flatten_pdf, quote_loosebox)
            pages.extend(page)
        except Exception as e:
            print(f"⚠️ Error processing page {page_num}: {e}")
            continue
    
    return pages

# Apply the monkey patch
import pdftext.extraction
pdftext.extraction._get_pages = _get_pages_no_multiprocessing

print("🔧 Environment variables set, importing modules...")

# Now import modules
from pathlib import Path
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

print("🔧 Initializing converter...")
converter = PdfConverter(create_model_dict())
print("✅ Converter initialized")

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Get the first PDF file
pdf_files = list(PDF_DIR.glob("*.pdf"))
if not pdf_files:
    print("❌ No PDF files found")
    sys.exit(1)

pdf = pdf_files[0]  # Process only the first file
print(f"🔄 Processing: {pdf.name} (size: {pdf.stat().st_size} bytes)")

try:
    print("🔧 Starting PDF conversion...")
    rendered = converter(str(pdf))
    print("✅ PDF converted, extracting text...")
    text, _, _ = text_from_rendered(rendered)
    output_file = OUT_DIR / f"{pdf.stem}.txt"
    output_file.write_text(text, encoding="utf-8")
    print(f"✅ Saved: {output_file.name}")
    print(f"📄 Text length: {len(text)} characters")
    print(f"📄 First 100 chars: {text[:100]}...")
except Exception as e:
    print(f"❌ Error processing {pdf.name}: {e}")
    import traceback
    traceback.print_exc()

print("✅ Test complete")
