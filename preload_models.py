# preload_models.py
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict

print("📦 Preloading Marker models...")
_ = PdfConverter(create_model_dict())
print("✅ Models downloaded and cached")
