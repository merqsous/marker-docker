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
from pathlib import Path
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

converter = PdfConverter(create_model_dict())

pdf_files = list(PDF_DIR.glob("*.pdf"))
print(f"📄 Found {len(pdf_files)} PDF files to process")

# Process only first 5 files for testing
pdf_files = pdf_files[:5]

for i, pdf in enumerate(pdf_files, 1):
    print(f"🔄 Processing {i}/{len(pdf_files)}: {pdf.name}")
    try:
        rendered = converter(str(pdf))
        text, _, _ = text_from_rendered(rendered)
        output_file = OUT_DIR / f"{pdf.stem}.txt"
        output_file.write_text(text, encoding="utf-8")
        print(f"✅ Saved: {output_file.name}")
        print(f"📄 Text length: {len(text)} characters")
    except Exception as e:
        print(f"❌ Error processing {pdf.name}: {e}")
        continue

print("✅ Done")
