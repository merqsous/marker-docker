#!/usr/bin/env python3
import os
import sys
import gc
import uuid
import json
import time
from pathlib import Path
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
import tempfile
import shutil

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
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Initialize services (lazy loading for memory management)
converter = None

def get_converter():
    global converter
    if converter is None:
        converter = PdfConverter(create_model_dict())
    return converter

# Job storage (in production, use Redis or database)
jobs = {}

@app.route('/')
def index():
    return jsonify({
        "service": "Marker PDF Processing API",
        "version": "1.0.0",
        "endpoints": {
            "process": "POST /process - Process single PDF",
            "status": "GET /status/<job_id> - Check job status",
            "download": "GET /download/<job_id> - Download result"
        }
    })

@app.route('/process', methods=['POST'])
def process_pdf():
    """Process a single PDF file"""
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Check if PDF
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({"error": "Only PDF files are supported"}), 400
        
        # Check file size (warn for large files)
        file.seek(0, 2)  # Seek to end
        file_size = file.tell()
        file.seek(0)  # Reset to beginning
        
        if file_size > 50 * 1024 * 1024:  # 50MB
            return jsonify({
                "error": "File too large. For files > 50MB, consider splitting into smaller documents.",
                "file_size": f"{file_size / (1024*1024):.1f}MB",
                "max_size": "50MB"
            }), 400
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_dir = tempfile.mkdtemp()
        input_path = os.path.join(temp_dir, filename)
        file.save(input_path)
        
        # Initialize job
        jobs[job_id] = {
            "status": "processing",
            "filename": filename,
            "started_at": time.time(),
            "progress": 0,
            "file_size": f"{file_size / (1024*1024):.1f}MB"
        }
        
        try:
            # Get converter (lazy loading)
            jobs[job_id]["progress"] = 10
            jobs[job_id]["status"] = "Initializing AI models..."
            
            converter = get_converter()
            
            # Process the PDF
            jobs[job_id]["progress"] = 25
            jobs[job_id]["status"] = "Extracting text..."
            
            rendered = converter(input_path)
            jobs[job_id]["progress"] = 75
            jobs[job_id]["status"] = "Formatting output..."
            
            text, _, _ = text_from_rendered(rendered)
            
            # Save result
            output_path = os.path.join(temp_dir, f"{job_id}.txt")
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(text)
            
            # Update job status
            jobs[job_id].update({
                "status": "completed",
                "progress": 100,
                "completed_at": time.time(),
                "output_file": output_path,
                "text_length": len(text),
                "download_url": f"/download/{job_id}"
            })
            
            # Cleanup memory aggressively
            del rendered, text
            gc.collect()
            gc.collect()
            
            return jsonify({
                "job_id": job_id,
                "status": "completed",
                "filename": filename,
                "text_length": jobs[job_id]["text_length"],
                "download_url": f"/download/{job_id}",
                "file_size": jobs[job_id]["file_size"]
            })
            
        except Exception as e:
            jobs[job_id].update({
                "status": "failed",
                "error": str(e),
                "completed_at": time.time()
            })
            return jsonify({"error": f"Processing failed: {str(e)}"}), 500
        
        finally:
            # Cleanup temp input file (but keep output file for download)
            if os.path.exists(input_path):
                os.remove(input_path)
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/status/<job_id>')
def get_status(job_id):
    """Check job status"""
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    
    job = jobs[job_id]
    response = {
        "job_id": job_id,
        "status": job["status"],
        "filename": job["filename"],
        "progress": job.get("progress", 0)
    }
    
    if job["status"] == "completed":
        response.update({
            "completed_at": job["completed_at"],
            "text_length": job["text_length"],
            "download_url": job["download_url"],
            "file_size": job.get("file_size", "Unknown")
        })
    elif job["status"] == "failed":
        response.update({
            "error": job["error"],
            "completed_at": job["completed_at"]
        })
    
    return jsonify(response)

@app.route('/download/<job_id>')
def download_result(job_id):
    """Download processed result"""
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    
    job = jobs[job_id]
    if job["status"] != "completed":
        return jsonify({"error": "Job not completed"}), 400
    
    output_file = job["output_file"]
    if not os.path.exists(output_file):
        return jsonify({"error": "Result file not found"}), 404
    
    # Generate download filename
    original_name = Path(job["filename"]).stem
    download_name = f"{original_name}_processed.txt"
    
    return send_file(
        output_file,
        as_attachment=True,
        download_name=download_name,
        mimetype='text/plain'
    )

@app.route('/health')
def health_check():
    return jsonify({
        "status": "healthy",
        "service": "marker-pdf-api",
        "active_jobs": len([j for j in jobs.values() if j["status"] == "processing"]),
        "memory_optimized": True
    })

@app.route('/cleanup', methods=['POST'])
def cleanup_old_jobs():
    """Clean up old completed jobs (older than 1 hour)"""
    current_time = time.time()
    one_hour_ago = current_time - 3600
    
    cleaned = 0
    jobs_to_remove = []
    
    for job_id, job in jobs.items():
        if job["status"] in ["completed", "failed"] and job.get("completed_at", 0) < one_hour_ago:
            # Clean up output file
            if "output_file" in job and os.path.exists(job["output_file"]):
                os.remove(job["output_file"])
            jobs_to_remove.append(job_id)
            cleaned += 1
    
    for job_id in jobs_to_remove:
        del jobs[job_id]
    
    return jsonify({
        "cleaned_jobs": cleaned,
        "remaining_jobs": len(jobs)
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)
