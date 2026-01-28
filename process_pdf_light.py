#!/usr/bin/env python3
import os
import sys
import gc
from pathlib import Path
import pdfplumber
import pytesseract
from PIL import Image
import io

# Set environment variables for single-threading
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

PDF_DIR = Path(os.environ.get("PDF_DIR", "/data/committe/pdfs"))
OUT_DIR = PDF_DIR / "committe_text"
OUT_DIR.mkdir(parents=True, exist_ok=True)

print("🔧 Using lightweight PDF processing (pdfplumber + OCR)")

pdf_files = list(PDF_DIR.glob("*.pdf"))
print(f"📄 Found {len(pdf_files)} PDF files to process")

# Process in batches of 5 for 7GB memory
batch_size = 5
total_batches = (len(pdf_files) + batch_size - 1) // batch_size

for batch_num in range(total_batches):
    start_idx = batch_num * batch_size
    end_idx = min(start_idx + batch_size, len(pdf_files))
    batch_files = pdf_files[start_idx:end_idx]
    
    print(f"\n🔄 Processing batch {batch_num + 1}/{total_batches} (files {start_idx + 1}-{end_idx})")
    
    for i, pdf in enumerate(batch_files, start_idx + 1):
        print(f"🔄 Processing {i}/{len(pdf_files)}: {pdf.name}")
        try:
            # Force garbage collection before processing
            gc.collect()
            
            full_text = ""
            
            # Extract text using pdfplumber
            with pdfplumber.open(pdf) as pdf_reader:
                for page_num, page in enumerate(pdf_reader.pages):
                    # Extract text from page
                    text = page.extract_text()
                    if text:
                        full_text += f"\n--- Page {page_num + 1} ---\n{text}\n"
                    
                    # OCR for images if needed
                    try:
                        images = page.images
                        for img in images:
                            # Get image data
                            x0, top, x1, bottom = img['x0'], img['top'], img['x1'], img['bottom']
                            page_image = page.within_bbox((x0, top, x1, bottom)).to_image()
                            pil_image = page_image.to_pil()
                            
                            # OCR the image
                            ocr_text = pytesseract.image_to_string(pil_image)
                            if ocr_text.strip():
                                full_text += f"\n--- OCR Image on Page {page_num + 1} ---\n{ocr_text}\n"
                    except Exception as ocr_error:
                        # Skip OCR if it fails
                        pass
            
            # Save the extracted text
            output_file = OUT_DIR / f"{pdf.stem}.txt"
            output_file.write_text(full_text, encoding="utf-8")
            print(f"✅ Saved: {output_file.name} ({len(full_text)} characters)")
            
            # Clean up to free memory
            del full_text
            gc.collect()
            
        except Exception as e:
            print(f"❌ Error processing {pdf.name}: {e}")
            gc.collect()
            continue
    
    print(f"✅ Batch {batch_num + 1} completed")
    
    # Ask if user wants to continue to next batch (except for last batch)
    if batch_num < total_batches - 1:
        response = input(f"\nContinue to next batch {batch_num + 2}/{total_batches}? (y/n): ")
        if response.lower() != 'y':
            print("🛑 Stopping at user request")
            break

print("✅ All batches completed!")
