#!/usr/bin/env python3
import os
import pypdf
from pathlib import Path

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
        chunk_filename = f"{input_path.stem}_chunk_{start_page+1}-{end_page}.pdf"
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
        
        print(f"Created chunk: {chunk_filename} (pages {start_page+1}-{end_page})")
    
    return chunks

def merge_text_results(text_chunks, output_path):
    """Merge processed text chunks into one file"""
    with open(output_path, 'w', encoding='utf-8') as f:
        for i, chunk_text in enumerate(text_chunks, 1):
            f.write(f"\n\n=== CHUNK {i} ===\n\n")
            f.write(chunk_text)
            f.write("\n\n")

if __name__ == "__main__":
    # Example usage
    input_pdf = "/path/to/your/large.pdf"
    output_dir = "/path/to/output"
    
    # Split into 50-page chunks
    chunks = split_pdf(input_pdf, output_dir, pages_per_chunk=50)
    
    print(f"Split into {len(chunks)} chunks:")
    for chunk in chunks:
        print(f"  {chunk['filename']}: pages {chunk['start_page']}-{chunk['end_page']}")
