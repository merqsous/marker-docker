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

# Import modules first
from pathlib import Path
import pdftext.extraction

# Check what functions are available
print("🔧 Available functions in pdftext.extraction:")
available_functions = [name for name in dir(pdftext.extraction) if not name.startswith('_')]
print(available_functions)

# Let's also check the original _get_pages function to understand its structure
print("🔧 Examining _get_pages source...")
try:
    import inspect
    print(inspect.getsource(pdftext.extraction._get_pages))
except Exception as e:
    print(f"Could not get source: {e}")

print("✅ Test complete")
