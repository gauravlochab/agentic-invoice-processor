"""
OCR service using Tesseract/EasyOCR or text extraction from PDFs.
"""
from typing import Dict, List, Optional
import io
import re

# Suppress pdfminer debug output BEFORE importing pdfplumber
def _suppress_pdfminer_debug():
    """Suppress pdfminer's verbose debug print statements."""
    try:
        import pdfminer.settings
        pdfminer.settings.STRICT = False
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.psparser
        pdfminer.psparser.STRICT = False
        # Disable debug attribute that controls print() statements
        if hasattr(pdfminer.psparser, 'PSStackParser'):
            pdfminer.psparser.PSStackParser.debug = 0
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.pdfinterp
        pdfminer.pdfinterp.STRICT = False
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.pdfparser
        pdfminer.pdfparser.STRICT = False
    except (ImportError, AttributeError):
        pass

_suppress_pdfminer_debug()

try:
    import pdfplumber
    import fitz  # PyMuPDF
    PDFLIBS_AVAILABLE = True
except ImportError:
    PDFLIBS_AVAILABLE = False

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

from app.core.logging import get_logger

logger = get_logger(__name__)


class OCRService:
    """
    Extract text from invoice documents.
    Tries text extraction first for PDFs (fast), falls back to OCR if needed.
    """
    
    def __init__(self, lang: str = "eng", confidence_threshold: float = 0.7):
        """
        Initialize OCR service.
        
        Args:
            lang: Language for OCR (e.g., 'eng' for English)
            confidence_threshold: Minimum confidence for OCR results
        """
        self.lang = lang
        self.confidence_threshold = confidence_threshold
        
        if not PDFLIBS_AVAILABLE:
            logger.warning("pdf_libraries_not_available", 
                          message="pdfplumber or PyMuPDF not installed")
        if not TESSERACT_AVAILABLE:
            logger.warning("tesseract_not_available",
                          message="pytesseract not installed")
    
    def extract_text(self, file_bytes: bytes, content_type: str) -> Dict:
        """
        Extract text from file based on content type.
        
        Args:
            file_bytes: File content as bytes
            content_type: MIME type of the file
            
        Returns:
            {
                "raw_text": str,
                "page_texts": List[str],
                "ocr_confidence": float,
                "method": "text_extraction" | "ocr"
            }
        """
        logger.info("extracting_text", content_type=content_type, size=len(file_bytes))
        
        if "pdf" in content_type.lower() or file_bytes[:4] == b'%PDF':
            return self._extract_from_pdf(file_bytes)
        elif "image" in content_type.lower() or content_type.lower() in ['image/jpeg', 'image/png', 'image/tiff']:
            return self._extract_from_image(file_bytes)
        else:
            raise ValueError(f"Unsupported content type: {content_type}")
    
    def _extract_from_pdf(self, pdf_bytes: bytes) -> Dict:
        """
        Extract text from PDF (try text extraction first, fallback to OCR).
        
        Fast path: Extract selectable text with pdfplumber
        Slow path: OCR each page if no text found
        """
        if not PDFLIBS_AVAILABLE:
            raise RuntimeError("PDF libraries not installed")
        
        page_texts = []
        method = "text_extraction"
        confidence = 1.0
        
        try:
            # Try text extraction first (fast path)
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    page_texts.append(text)
            
            raw_text = "\n\n".join(page_texts)
            
            # If we got very little text, might be scanned - try OCR
            if len(raw_text.strip()) < 50:
                logger.info("low_text_detected", char_count=len(raw_text), 
                           message="Trying OCR fallback")
                return self._ocr_pdf_pages(pdf_bytes)
            
            logger.info("pdf_text_extracted", pages=len(page_texts), 
                       chars=len(raw_text), method=method)
            
        except Exception as e:
            logger.error("pdf_extraction_failed", error=str(e))
            # Try OCR fallback
            return self._ocr_pdf_pages(pdf_bytes)
        
        return {
            "raw_text": self.normalize_text(raw_text),
            "page_texts": [self.normalize_text(t) for t in page_texts],
            "ocr_confidence": confidence,
            "method": method
        }
    
    def _ocr_pdf_pages(self, pdf_bytes: bytes) -> Dict:
        """OCR each page of a PDF that doesn't have selectable text."""
        if not TESSERACT_AVAILABLE:
            raise RuntimeError("Tesseract not installed for OCR")
        
        page_texts = []
        confidences = []
        
        try:
            # Convert PDF pages to images and OCR
            pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
            
            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]
                # Render page to image
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
                img_bytes = pix.tobytes("png")
                
                # OCR the image
                image = Image.open(io.BytesIO(img_bytes))
                text = pytesseract.image_to_string(image, lang=self.lang)
                page_texts.append(text)
                
                # Get confidence (simplified - real implementation would parse detailed data)
                confidences.append(0.8)  # Placeholder
            
            pdf_document.close()
            
        except Exception as e:
            logger.error("ocr_pdf_failed", error=str(e))
            raise
        
        raw_text = "\n\n".join(page_texts)
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        
        logger.info("pdf_ocr_completed", pages=len(page_texts), 
                   confidence=avg_confidence)
        
        return {
            "raw_text": self.normalize_text(raw_text),
            "page_texts": [self.normalize_text(t) for t in page_texts],
            "ocr_confidence": avg_confidence,
            "method": "ocr"
        }
    
    def _extract_from_image(self, image_bytes: bytes) -> Dict:
        """
        Extract text from image using OCR (Tesseract).
        """
        if not TESSERACT_AVAILABLE:
            raise RuntimeError("Tesseract not installed")
        
        try:
            image = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(image, lang=self.lang)
            
            # Simplified confidence (real impl would use image_to_data for detailed conf)
            confidence = 0.8
            
            logger.info("image_ocr_completed", chars=len(text), confidence=confidence)
            
            return {
                "raw_text": self.normalize_text(text),
                "page_texts": [self.normalize_text(text)],
                "ocr_confidence": confidence,
                "method": "ocr"
            }
        except Exception as e:
            logger.error("image_ocr_failed", error=str(e))
            raise
    
    def normalize_text(self, text: str) -> str:
        """
        Normalize extracted text (whitespace, hyphenation).
        
        Args:
            text: Raw extracted text
            
        Returns:
            Normalized text
        """
        if not text:
            return ""
        
        # Remove excess whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Join hyphenated words at line breaks
        text = re.sub(r'-\s+', '', text)
        
        # Normalize unicode quotes and dashes
        text = text.replace('\u2018', "'").replace('\u2019', "'")
        text = text.replace('\u201c', '"').replace('\u201d', '"')
        text = text.replace('\u2013', '-').replace('\u2014', '-')
        
        return text.strip()


# Singleton instance
ocr_service = OCRService()
