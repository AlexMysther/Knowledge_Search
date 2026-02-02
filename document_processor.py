"""
Document Processor module.
Extracts raw text from various document formats (PDF, DOCX, PPTX, TXT).
This is a "dumb" extractor - no AI, just text extraction.
"""

import os
from pathlib import Path

# PDF extraction
try:
    from PyPDF2 import PdfReader
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False
    print("Warning: PyPDF2 not installed. PDF support disabled.")

# DOCX extraction
try:
    from docx import Document as DocxDocument
    DOCX_SUPPORT = True
except ImportError:
    DOCX_SUPPORT = False
    print("Warning: python-docx not installed. DOCX support disabled.")

# PPTX extraction
try:
    from pptx import Presentation
    PPTX_SUPPORT = True
except ImportError:
    PPTX_SUPPORT = False
    print("Warning: python-pptx not installed. PPTX support disabled.")


class DocumentProcessor:
    """
    Extracts text from various document formats.
    Supported: PDF, DOCX, PPTX, TXT
    """
    
    SUPPORTED_EXTENSIONS = {'.pdf', '.docx', '.pptx', '.txt', '.md'}
    
    def __init__(self):
        """Initialize the document processor."""
        self.supported = []
        if PDF_SUPPORT:
            self.supported.append('.pdf')
        if DOCX_SUPPORT:
            self.supported.append('.docx')
        if PPTX_SUPPORT:
            self.supported.append('.pptx')
        self.supported.extend(['.txt', '.md'])  # Always supported
    
    def get_supported_formats(self):
        """Return list of supported file extensions."""
        return self.supported.copy()
    
    def is_supported(self, filename):
        """Check if a file format is supported."""
        ext = Path(filename).suffix.lower()
        return ext in self.supported
    
    def extract_text(self, file_path):
        """
        Extract text from a document.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            dict with 'success', 'text', 'error', 'metadata'
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            return {
                'success': False,
                'text': None,
                'error': f"File not found: {file_path}",
                'metadata': {}
            }
        
        ext = file_path.suffix.lower()
        
        if ext not in self.supported:
            return {
                'success': False,
                'text': None,
                'error': f"Unsupported format: {ext}. Supported: {self.supported}",
                'metadata': {}
            }
        
        try:
            if ext == '.pdf':
                return self._extract_from_pdf(file_path)
            elif ext == '.docx':
                return self._extract_from_docx(file_path)
            elif ext == '.pptx':
                return self._extract_from_pptx(file_path)
            elif ext in ['.txt', '.md']:
                return self._extract_from_text(file_path)
            else:
                return {
                    'success': False,
                    'text': None,
                    'error': f"No extractor for: {ext}",
                    'metadata': {}
                }
        except Exception as e:
            return {
                'success': False,
                'text': None,
                'error': f"Extraction error: {str(e)}",
                'metadata': {}
            }
    
    def _extract_from_pdf(self, file_path):
        """Extract text from PDF file."""
        if not PDF_SUPPORT:
            return {
                'success': False,
                'text': None,
                'error': "PDF support not available. Install PyPDF2.",
                'metadata': {}
            }
        
        reader = PdfReader(str(file_path))
        
        text_parts = []
        for page_num, page in enumerate(reader.pages, 1):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(f"--- Page {page_num} ---\n{page_text}")
        
        full_text = "\n\n".join(text_parts)
        
        metadata = {
            'format': 'pdf',
            'pages': len(reader.pages),
            'filename': file_path.name
        }
        
        # Try to get PDF metadata
        if reader.metadata:
            if reader.metadata.title:
                metadata['title'] = reader.metadata.title
            if reader.metadata.author:
                metadata['author'] = reader.metadata.author
        
        return {
            'success': True,
            'text': full_text,
            'error': None,
            'metadata': metadata
        }
    
    def _extract_from_docx(self, file_path):
        """Extract text from DOCX file."""
        if not DOCX_SUPPORT:
            return {
                'success': False,
                'text': None,
                'error': "DOCX support not available. Install python-docx.",
                'metadata': {}
            }
        
        doc = DocxDocument(str(file_path))
        
        text_parts = []
        
        # Extract paragraphs
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)
        
        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_text:
                    text_parts.append(" | ".join(row_text))
        
        full_text = "\n\n".join(text_parts)
        
        metadata = {
            'format': 'docx',
            'paragraphs': len(doc.paragraphs),
            'tables': len(doc.tables),
            'filename': file_path.name
        }
        
        # Try to get document properties
        if doc.core_properties:
            if doc.core_properties.title:
                metadata['title'] = doc.core_properties.title
            if doc.core_properties.author:
                metadata['author'] = doc.core_properties.author
        
        return {
            'success': True,
            'text': full_text,
            'error': None,
            'metadata': metadata
        }
    
    def _extract_from_pptx(self, file_path):
        """Extract text from PowerPoint file."""
        if not PPTX_SUPPORT:
            return {
                'success': False,
                'text': None,
                'error': "PPTX support not available. Install python-pptx.",
                'metadata': {}
            }
        
        prs = Presentation(str(file_path))
        
        text_parts = []
        
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_texts = [f"--- Slide {slide_num} ---"]
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_texts.append(shape.text)
                
                # Extract from tables in slides
                if shape.has_table:
                    for row in shape.table.rows:
                        row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_text:
                            slide_texts.append(" | ".join(row_text))
            
            if len(slide_texts) > 1:  # More than just the header
                text_parts.append("\n".join(slide_texts))
        
        full_text = "\n\n".join(text_parts)
        
        metadata = {
            'format': 'pptx',
            'slides': len(prs.slides),
            'filename': file_path.name
        }
        
        return {
            'success': True,
            'text': full_text,
            'error': None,
            'metadata': metadata
        }
    
    def _extract_from_text(self, file_path):
        """Extract text from plain text file."""
        # Try different encodings
        encodings = ['utf-8', 'latin-1', 'cp1252']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    text = f.read()
                
                return {
                    'success': True,
                    'text': text,
                    'error': None,
                    'metadata': {
                        'format': 'txt',
                        'encoding': encoding,
                        'filename': file_path.name,
                        'lines': text.count('\n') + 1
                    }
                }
            except UnicodeDecodeError:
                continue
        
        return {
            'success': False,
            'text': None,
            'error': "Could not decode text file with any supported encoding",
            'metadata': {}
        }


def extract_text_from_file(file_path):
    """
    Convenience function to extract text from a file.
    
    Args:
        file_path: Path to the document
        
    Returns:
        Extracted text as string, or None if extraction failed
    """
    processor = DocumentProcessor()
    result = processor.extract_text(file_path)
    
    if result['success']:
        return result['text']
    else:
        print(f"Extraction failed: {result['error']}")
        return None


# For testing
if __name__ == "__main__":
    processor = DocumentProcessor()
    print(f"Supported formats: {processor.get_supported_formats()}")
    
    # Test with a sample file if provided
    import sys
    if len(sys.argv) > 1:
        test_file = sys.argv[1]
        print(f"\nTesting extraction from: {test_file}")
        result = processor.extract_text(test_file)
        
        if result['success']:
            print(f"Metadata: {result['metadata']}")
            print(f"Text preview (first 500 chars):\n{result['text'][:500]}...")
        else:
            print(f"Error: {result['error']}")