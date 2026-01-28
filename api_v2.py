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
import pypdf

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
app.config['MAX_CONTENT_LENGTH'] = 1000 * 1024 * 1024  # 1GB max file size

# Initialize services (lazy loading for memory management)
converter = None

def get_converter():
    global converter
    if converter is None:
        converter = PdfConverter(create_model_dict())
    return converter

def split_pdf(input_path, output_dir, pages_per_chunk=50):
    """Split a large PDF into smaller chunks"""
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Open the input PDF
    reader = pypdf.PdfReader(input_path)
    total_pages = len(reader.pages)
    
    chunks = []
    
    # Split into chunks
    for start_page in range(0, total_pages, pages_per_chunk):
        end_page = min(start_page + pages_per_chunk, total_pages)
        
        # Create a new PDF writer
        writer = pypdf.PdfWriter()
        
        # Add pages to this chunk
        for page_num in range(start_page, end_page):
            writer.add_page(reader.pages[page_num])
        
        # Save the chunk
        chunk_filename = f"chunk_{start_page+1}-{end_page}.pdf"
        chunk_path = output_dir / chunk_filename
        
        with open(chunk_path, 'wb') as f:
            writer.write(f)
        
        chunks.append({
            'filename': chunk_filename,
            'path': str(chunk_path),
            'start_page': start_page + 1,
            'end_page': end_page,
            'page_count': end_page - start_page
        })
    
    return chunks

# Job storage (in production, use Redis or database)
jobs = {}

@app.route('/')
def index():
    return jsonify({
        "service": "Marker PDF Processing API",
        "version": "2.0.0",
        "features": ["PDF splitting for large documents", "Enhanced memory management"],
        "endpoints": {
            "process": "POST /process - Process single PDF (with splitting for large files)",
            "status": "GET /status/<job_id> - Check job status",
            "download": "GET /download/<job_id> - Download result"
        }
    })

@app.route('/process', methods=['POST'])
def process_pdf():
    """Process a single PDF file with splitting for large documents"""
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
        
        # Check file size
        file.seek(0, 2)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > 1000 * 1024 * 1024:  # 1GB
            return jsonify({
                "error": "File too large. Maximum size is 1GB.",
                "file_size": f"{file_size / (1024*1024):.1f}MB",
                "max_size": "1GB"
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
            jobs[job_id]["progress"] = 5
            jobs[job_id]["status"] = "Initializing AI models..."
            
            converter = get_converter()
            
            # Check if PDF needs splitting
            import pypdf
            reader = pypdf.PdfReader(input_path)
            total_pages = len(reader.pages)
            
            jobs[job_id]["total_pages"] = total_pages
            jobs[job_id]["status"] = f"Analyzing {total_pages} pages..."
            
            if total_pages > 100:
                # Split into chunks
                jobs[job_id]["status"] = f"Splitting {total_pages} pages into chunks..."
                jobs[job_id]["progress"] = 10
                
                chunks_dir = os.path.join(temp_dir, "chunks")
                chunks = split_pdf(input_path, chunks_dir, pages_per_chunk=50)
                
                jobs[job_id]["chunks"] = len(chunks)
                jobs[job_id]["status"] = f"Processing {len(chunks)} chunks..."
                
                all_text = []
                
                for i, chunk in enumerate(chunks):
                    chunk_progress = 20 + (i * 60 // len(chunks))
                    jobs[job_id]["progress"] = chunk_progress
                    jobs[job_id]["status"] = f"Processing chunk {i+1}/{len(chunks)} (pages {chunk['start_page']}-{chunk['end_page']})..."
                    
                    # Process chunk
                    rendered = converter(chunk['path'])
                    text, _, _ = text_from_rendered(rendered)
                    all_text.append(f"\n\n=== PAGES {chunk['start_page']}-{chunk['end_page']} ===\n\n")
                    all_text.append(text)
                    
                    # Cleanup memory
                    del rendered, text
                    gc.collect()
                    gc.collect()
                
                # Combine all text
                jobs[job_id]["progress"] = 85
                jobs[job_id]["status"] = "Combining results..."
                
                final_text = "".join(all_text)
                
            else:
                # Process normally (no splitting needed)
                jobs[job_id]["progress"] = 25
                jobs[job_id]["status"] = "Extracting text..."
                
                rendered = converter(input_path)
                text, _, _ = text_from_rendered(rendered)
                final_text = text
            
            # Save result
            jobs[job_id]["progress"] = 90
            jobs[job_id]["status"] = "Saving results..."
            
            output_path = os.path.join(temp_dir, f"{job_id}.txt")
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_text)
            
            # Update job status
            jobs[job_id].update({
                "status": "completed",
                "progress": 100,
                "completed_at": time.time(),
                "output_file": output_path,
                "text_length": len(final_text),
                "download_url": f"/download/{job_id}",
                "total_pages_processed": total_pages
            })
            
            # Cleanup memory aggressively
            if 'rendered' in locals():
                del rendered
            if 'text' in locals():
                del text
            del final_text
            gc.collect()
            gc.collect()
            
            return jsonify({
                "job_id": job_id,
                "status": "completed",
                "filename": filename,
                "text_length": jobs[job_id]["text_length"],
                "download_url": f"/download/{job_id}",
                "file_size": jobs[job_id]["file_size"],
                "total_pages": total_pages,
                "chunks_processed": jobs[job_id].get("chunks", 1)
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
            "file_size": job.get("file_size", "Unknown"),
            "total_pages": job.get("total_pages_processed", "Unknown"),
            "chunks_processed": job.get("chunks", 1)
        })
    elif job["status"] == "failed":
        response.update({
            "error": job["error"],
            "completed_at": job["completed_at"]
        })
    else:
        # Include current progress info for active jobs
        if "total_pages" in job:
            response["total_pages"] = job["total_pages"]
        if "chunks" in job:
            response["chunks"] = job["chunks"]
    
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
        "service": "marker-pdf-api-v2",
        "active_jobs": len([j for j in jobs.values() if j["status"] == "processing"]),
        "memory_optimized": True,
        "pdf_splitting": True,
        "max_file_size": "1GB"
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
