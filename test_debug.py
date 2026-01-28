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

print("🔧 Environment variables set, importing modules...")

# Import modules first to see the original function
from pathlib import Path
import pdftext.extraction

# Let's examine the original _get_pages function
print("🔧 Examining original _get_pages function...")
import inspect
try:
    print(inspect.signature(pdftext.extraction._get_pages))
except Exception as e:
    print(f"Could not get signature: {e}")

# Now import marker modules
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

print("🔧 Initializing converter...")
converter = PdfConverter(create_model_dict())
print("✅ Converter initialized")

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Get a smaller PDF file for testing
pdf_files = list(PDF_DIR.glob("*.pdf"))
if not pdf_files:
    print("❌ No PDF files found")
    sys.exit(1)

# Find a small PDF file (under 1MB)
small_pdfs = [p for p in pdf_files if p.stat().st_size < 1024*1024]
if small_pdfs:
    pdf = small_pdfs[0]
else:
    pdf = pdf_files[0]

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
    if len(text) > 0:
        print(f"📄 First 100 chars: {text[:100]}...")
    else:
        print("⚠️ No text extracted")
except Exception as e:
    print(f"❌ Error processing {pdf.name}: {e}")
    import traceback
    traceback.print_exc()

print("✅ Test complete")
