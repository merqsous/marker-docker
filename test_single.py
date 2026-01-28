import os
import multiprocessing as mp

# 🔒 HARD disable multiprocessing (macOS Docker safe)
os.environ["PDFTEXT_WORKERS"] = "0"
os.environ["PDFTEXT_DISABLE_MULTIPROCESSING"] = "1"

# Force spawn method for any remaining multiprocessing
try:
    mp.set_start_method('spawn', force=True)
except RuntimeError:
    pass

# Prevent BLAS / OpenMP spawning threads
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

from pathlib import Path
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

print("🔧 Initializing converter...")
converter = PdfConverter(create_model_dict())
print("✅ Converter initialized")

# Get the first PDF file
pdf_files = list(PDF_DIR.glob("*.pdf"))
if not pdf_files:
    print("❌ No PDF files found")
    exit(1)

pdf = pdf_files[0]  # Process only the first file
print(f"🔄 Processing: {pdf.name}")

try:
    rendered = converter(str(pdf))
    text, _, _ = text_from_rendered(rendered)
    output_file = OUT_DIR / f"{pdf.stem}.txt"
    output_file.write_text(text, encoding="utf-8")
    print(f"✅ Saved: {output_file.name}")
    print(f"📄 Text length: {len(text)} characters")
except Exception as e:
    print(f"❌ Error processing {pdf.name}: {e}")
    import traceback
    traceback.print_exc()

print("✅ Test complete")
