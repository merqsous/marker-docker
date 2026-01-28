#!/usr/bin/env python3
from google.cloud import documentai
import json

def process_document(project_id, location, processor_id, file_path):
    """Process a document with Document AI"""
    from google.api_core.client_options import ClientOptions
    
    # Set up client options
    opts = ClientOptions(api_endpoint=f"{location}-documentai.googleapis.com")
    client = documentai.DocumentProcessorServiceClient(client_options=opts)
    
    # Read the file
    with open(file_path, "rb") as image_file:
        image_content = image_file.read()
    
    # Create the request
    raw_document = documentai.RawDocument(
        content=image_content,
        mime_type="application/pdf"
    )
    
    request = documentai.ProcessRequest(
        name=processor_id,
        raw_document=raw_document
    )
    
    # Process the document
    result = client.process_document(request=request)
    document = result.document
    
    # Extract text
    text = document.text
    print(f"Extracted text length: {len(text)} characters")
    print(f"First 500 characters:\n{text[:500]}")
    
    return document

# Test the function
if __name__ == "__main__":
    PROJECT_ID = "pdf-marker-485622"
    LOCATION = "us"
    PROCESSOR_ID = "projects/917232428962/locations/us/processors/c8d542f79079b770"  # Replace with actual processor ID
    FILE_PATH = "/Users/moaztalal/Library/CloudStorage/GoogleDrive-moatherqsous@gmail.com/Shared drives/Huja/files/committe/pdfs/file_6713_committe.pdf"
    
    try:
        result = process_document(PROJECT_ID, LOCATION, PROCESSOR_ID, FILE_PATH)
        print("✅ Document AI processing successful!")
    except Exception as e:
        print(f"❌ Error: {e}")
