#!/usr/bin/env python3
import os
import sys
import gc
import uuid
import json
import time
from pathlib import Path
from flask import Flask, request, jsonify
from google.cloud import storage
import stripe

# Set environment variables for single-threading
os.environ["PDFTEXT_WORKERS"] = "0"
os.environ["PDFTEXT_DISABLE_MULTIPROCESSING"] = "1"
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"
os.environ["NUMEXPR_NUM_THREADS"] = "2"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "max_split_size_mb:64"

# Apply monkey patch to disable multiprocessing
import pdftext.extraction

def _get_pages_single_threaded(pdf_path, page_range=None, flatten_pdf=False, quote_loosebox=True, workers=None):
    """Single-threaded version of _get_pages that avoids multiprocessing"""
    from pdftext.extraction import _load_pdf, get_pages
    
    pdf_doc = _load_pdf(pdf_path, flatten_pdf)
    if page_range is None:
        page_range = range(len(pdf_doc))
    
    pages = get_pages(pdf_doc, page_range, flatten_pdf, quote_loosebox)
    pdf_doc.close()
    return pages

pdftext.extraction._get_pages = _get_pages_single_threaded

# Import marker modules
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

# Initialize Flask app
app = Flask(__name__)

# Initialize services
storage_client = storage.Client()
converter = PdfConverter(create_model_dict())

# Stripe configuration (you'll need to set this up)
stripe.api_key = os.environ.get('STRIPE_SECRET_KEY')

# Pricing
PRICE_PER_100_PAGES = 100  # $1.00 in cents

@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "service": "marker-pdf-api"})

@app.route('/process', methods=['POST'])
def process_pdf():
    try:
        # Get file from request
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Check if PDF
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({"error": "Only PDF files are supported"}), 400
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        
        # Upload to Cloud Storage
        bucket = storage_client.bucket('marker-pdf-inputs')
        blob = bucket.blob(f"{job_id}/{file.filename}")
        blob.upload_from_file(file)
        
        # Process the PDF
        input_path = f"/tmp/{job_id}_{file.filename}"
        blob.download_to_filename(input_path)
        
        # Extract text using marker
        rendered = converter(input_path)
        text, _, _ = text_from_rendered(rendered)
        
        # Save to Cloud Storage
        output_bucket = storage_client.bucket('marker-pdf-outputs')
        output_blob = output_bucket.blob(f"{job_id}/result.txt")
        output_blob.upload_from_string(text, content_type='text/plain')
        
        # Cleanup
        os.remove(input_path)
        del rendered, text
        gc.collect()
        
        return jsonify({
            "job_id": job_id,
            "status": "completed",
            "output_url": f"gs://marker-pdf-outputs/{job_id}/result.txt",
            "download_url": f"https://storage.googleapis.com/marker-pdf-outputs/{job_id}/result.txt"
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/batch', methods=['POST'])
def batch_process():
    """Process multiple PDFs with payment"""
    try:
        # Get payment token
        payment_token = request.json.get('payment_token')
        if not payment_token:
            return jsonify({"error": "Payment token required"}), 400
        
        # Count files and calculate cost
        files = request.files.getlist('files')
        if not files:
            return jsonify({"error": "No files provided"}), 400
        
        # Calculate pages (simplified - you'd need to count actual pages)
        estimated_pages = len(files) * 10  # Assume 10 pages per PDF
        cost_cents = (estimated_pages // 100) * PRICE_PER_100_PAGES
        
        # Process payment
        try:
            charge = stripe.Charge.create(
                amount=cost_cents,
                currency='usd',
                source=payment_token,
                description=f"Process {len(files)} PDFs"
            )
        except stripe.error.StripeError as e:
            return jsonify({"error": f"Payment failed: {str(e)}"}), 400
        
        # Process files
        job_id = str(uuid.uuid4())
        results = []
        
        for file in files:
            if file.filename.lower().endswith('.pdf'):
                # Upload to Cloud Storage
                bucket = storage_client.bucket('marker-pdf-inputs')
                blob = bucket.blob(f"{job_id}/{file.filename}")
                blob.upload_from_file(file)
                
                # Process
                input_path = f"/tmp/{job_id}_{file.filename}"
                blob.download_to_filename(input_path)
                
                rendered = converter(input_path)
                text, _, _ = text_from_rendered(rendered)
                
                # Save result
                output_bucket = storage_client.bucket('marker-pdf-outputs')
                output_blob = output_bucket.blob(f"{job_id}/{file.filename}.txt")
                output_blob.upload_from_string(text, content_type='text/plain')
                
                results.append({
                    "filename": file.filename,
                    "output_url": f"gs://marker-pdf-outputs/{job_id}/{file.filename}.txt",
                    "download_url": f"https://storage.googleapis.com/marker-pdf-outputs/{job_id}/{file.filename}.txt"
                })
                
                # Cleanup
                os.remove(input_path)
                del rendered, text
                gc.collect()
        
        return jsonify({
            "job_id": job_id,
            "status": "completed",
            "files_processed": len(results),
            "charge_id": charge.id,
            "amount": cost_cents,
            "results": results
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/status/<job_id>')
def get_status(job_id):
    """Check job status"""
    try:
        output_bucket = storage_client.bucket('marker-pdf-outputs')
        blobs = list(output_bucket.list_blobs(prefix=f"{job_id}/"))
        
        if blobs:
            return jsonify({
                "job_id": job_id,
                "status": "completed",
                "files": len(blobs)
            })
        else:
            return jsonify({
                "job_id": job_id,
                "status": "processing"
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)
