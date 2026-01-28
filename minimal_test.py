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

print("🔧 Environment variables set")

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
print("🔧 Applied monkey patch")

# Now import marker modules
print("🔧 Importing marker modules...")
from pathlib import Path
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

print("🔧 Creating converter...")
converter = PdfConverter(create_model_dict())
print("✅ Converter created successfully")

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
pdf_files = list(PDF_DIR.glob("*.pdf"))
print(f"📄 Found {len(pdf_files)} PDF files")

if pdf_files:
    pdf = pdf_files[0]
    print(f"🔄 Processing first file: {pdf.name}")
    try:
        rendered = converter(str(pdf))
        text, _, _ = text_from_rendered(rendered)
        print(f"✅ Successfully processed {pdf.name}")
        print(f"📄 Text length: {len(text)} characters")
        if len(text) > 0:
            print(f"📄 First 100 chars: {text[:100]}...")
        else:
            print("⚠️ No text extracted")
    except Exception as e:
        print(f"❌ Error processing {pdf.name}: {e}")
        import traceback
        traceback.print_exc()
else:
    print("❌ No PDF files found")

print("✅ Test complete")
