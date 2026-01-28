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

print("🔧 Importing marker modules...")

try:
    from marker.models import create_model_dict
    print("✅ Imported create_model_dict")
except Exception as e:
    print(f"❌ Error importing create_model_dict: {e}")
    exit(1)

try:
    print("🔧 Creating model dict...")
    model_dict = create_model_dict()
    print("✅ Model dict created")
except Exception as e:
    print(f"❌ Error creating model dict: {e}")
    import traceback
    traceback.print_exc()
    exit(1)

try:
    from marker.converters.pdf import PdfConverter
    print("🔧 Creating PDF converter...")
    converter = PdfConverter(model_dict)
    print("✅ PDF converter created")
except Exception as e:
    print(f"❌ Error creating PDF converter: {e}")
    import traceback
    traceback.print_exc()
    exit(1)

print("✅ All marker components initialized successfully")
