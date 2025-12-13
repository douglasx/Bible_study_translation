"""Module for extracting text from PDFs and creating translated PDFs."""

import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from config import Config


class PDFProcessor:
    """Extract and process PDF content."""
    
    def __init__(self):
        """Initialize PDF processor."""
        pass
    
    def extract_text_with_layout(self, pdf_path: Path) -> List[Dict]:
        """
        Extract text from PDF while preserving layout information.
        
        Args:
            pdf_path: Path to input PDF
            
        Returns:
            List of text blocks with position information
        """
        try:
            doc = fitz.open(pdf_path)
            all_blocks = []
            
            for page_num, page in enumerate(doc):
                # Get text blocks with position
                blocks = page.get_text("dict")["blocks"]
                
                for block in blocks:
                    if "lines" in block:  # Text block
                        for line in block["lines"]:
                            for span in line["spans"]:
                                text_info = {
                                    "page": page_num,
                                    "text": span["text"],
                                    "bbox": span["bbox"],  # (x0, y0, x1, y1)
                                    "size": span["size"],
                                    "font": span["font"],
                                    "color": span["color"]
                                }
                                all_blocks.append(text_info)
            
            doc.close()
            print(f"Extracted {len(all_blocks)} text blocks from {pdf_path.name}")
            return all_blocks
            
        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            return []
    
    def extract_simple_text(self, pdf_path: Path) -> str:
        """
        Extract all text from PDF as a single string.
        
        Args:
            pdf_path: Path to input PDF
            
        Returns:
            Extracted text
        """
        try:
            doc = fitz.open(pdf_path)
            text = ""
            
            for page in doc:
                text += page.get_text()
            
            doc.close()
            return text
            
        except Exception as e:
            print(f"Error extracting text: {e}")
            return ""
    
    def create_translated_pdf(self, original_blocks: List[Dict], 
                            translated_texts: List[str],
                            output_path: Path):
        """
        Create a new PDF with translated text using original layout.
        
        Args:
            original_blocks: Original text blocks with layout info
            translated_texts: Translated text strings
            output_path: Path to save translated PDF
        """
        try:
            # Create PDF with reportlab
            c = canvas.Canvas(str(output_path), pagesize=letter)
            
            # Group blocks by page
            pages = {}
            for i, block in enumerate(original_blocks):
                page_num = block["page"]
                if page_num not in pages:
                    pages[page_num] = []
                
                if i < len(translated_texts):
                    block["translated"] = translated_texts[i]
                    pages[page_num].append(block)
            
            # Draw each page
            for page_num in sorted(pages.keys()):
                for block in pages[page_num]:
                    x0, y0, x1, y1 = block["bbox"]
                    
                    # Convert coordinates (PDF origin is bottom-left)
                    page_height = 792  # letter size height
                    y = page_height - y1
                    
                    # Set font size
                    font_size = block.get("size", 12)
                    c.setFont("Helvetica", font_size)
                    
                    # Draw translated text
                    translated_text = block.get("translated", block["text"])
                    c.drawString(x0, y, translated_text)
                
                c.showPage()
            
            c.save()
            print(f"Created translated PDF: {output_path}")
            
        except Exception as e:
            print(f"Error creating translated PDF: {e}")


if __name__ == "__main__":
    # Test PDF processing
    processor = PDFProcessor()
    # test_pdf = Config.DOWNLOADS_DIR / "20260101.pdf"
    # if test_pdf.exists():
    #     blocks = processor.extract_text_with_layout(test_pdf)
    #     print(f"Found {len(blocks)} text blocks")
