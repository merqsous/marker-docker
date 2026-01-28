#!/usr/bin/env python3
from google.api_core.client_options import ClientOptions
from google.cloud import documentai

def create_processor_sample(
    project_id: str, location: str, processor_display_name: str, processor_type: str
) -> str:
    """Create a Document AI processor"""
    # You must set the api_endpoint if you use a location other than 'us'.
    opts = ClientOptions(api_endpoint=f"{location}-documentai.googleapis.com")

    client = documentai.DocumentProcessorServiceClient(client_options=opts)

    # The full resource name of the location
    # e.g.: projects/project_id/locations/location
    parent = client.common_location_path(project_id, location)

    # Create a processor
    processor = client.create_processor(
        parent=parent,
        processor=documentai.Processor(
            display_name=processor_display_name, type_=processor_type
        ),
    )

    # Print the processor information
    print(f"✅ Processor Name: {processor.name}")
    print(f"✅ Processor Display Name: {processor.display_name}")
    print(f"✅ Processor Type: {processor.type_}")
    
    return processor.name

# Create the processor
if __name__ == "__main__":
    PROJECT_ID = "pdf-marker-485622"
    LOCATION = "us"  # or "eu"
    PROCESSOR_DISPLAY_NAME = "test-ocr-processor"
    PROCESSOR_TYPE = "OCR_PROCESSOR"  # For general text extraction
    
    try:
        processor_name = create_processor_sample(
            PROJECT_ID, LOCATION, PROCESSOR_DISPLAY_NAME, PROCESSOR_TYPE
        )
        print(f"\n🎉 Processor created successfully!")
        print(f"📝 Use this processor name in your test script: {processor_name}")
    except Exception as e:
        print(f"❌ Error: {e}")
        print("\n💡 Make sure you've authenticated:")
        print("   gcloud auth application-default login")
        print("\n💡 Make sure Document AI API is enabled:")
        print("   gcloud services enable documentai.googleapis.com")
