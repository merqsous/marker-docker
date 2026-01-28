#!/usr/bin/env python3
from google.cloud import vision
import json

def process_pdf_with_vision(project_id, file_path):
    """Process PDF with Google Vision API"""
    client = vision.ImageAnnotatorClient()
    
    # Read the PDF file
    with open(file_path, "rb") as pdf_file:
        content = pdf_file.read()
    
    # Create the request
    image = vision.Image(content=content)
    
    # Perform OCR
    response = client.document_text_detection(image=image)
    document = response.full_text_annotation
    
    # Extract text
    text = document.text
    print(f"✅ Vision API processing complete!")
    print(f"📄 Extracted text length: {len(text)} characters")
    print(f"📊 Pages processed: {len(document.pages)}")
    print(f"\n📝 First 500 characters:")
    print("=" * 50)
    print(text[:500])
    print("=" * 50)
    
    return document

# Test the function
if __name__ == "__main__":
    PROJECT_ID = "pdf-marker-485622"
    FILE_PATH = "/Users/moaztalal/Library/CloudStorage/GoogleDrive-moatherqsous@gmail.com/Shared drives/Huja/files/committe/pdfs/file_6713_committe.pdf"
    
    try:
        import time
        start_time = time.time()
        
        result = process_pdf_with_vision(PROJECT_ID, FILE_PATH)
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        print(f"\n⚡ Processing time: {processing_time:.2f} seconds")
        print(f"💰 Estimated cost: ${processing_time * 0.0000015:.6f}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("\n💡 Make sure you've authenticated:")
        print("   gcloud auth application-default login")
