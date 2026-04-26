"""
Document Processor for AI Study Assistant.
Handles PDF and text file parsing with text cleaning.
"""

import re
import io


def extract_text_from_pdf(file_stream):
    """
    Extract text from a PDF file stream.
    
    Args:
        file_stream: A file-like object containing PDF data.
    
    Returns:
        str: Extracted and cleaned text from all pages.
    """
    import pdfplumber

    text_parts = []
    try:
        with pdfplumber.open(file_stream) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        raise ValueError(f"Failed to parse PDF: {str(e)}")

    if not text_parts:
        raise ValueError("No text could be extracted from the PDF. It may be image-based or empty.")

    return clean_text("\n\n".join(text_parts))


def extract_text_from_txt(file_stream):
    """
    Extract text from a plain text file stream.
    
    Args:
        file_stream: A file-like object containing text data.
    
    Returns:
        str: Cleaned text content.
    """
    try:
        raw = file_stream.read()
        if isinstance(raw, bytes):
            text = raw.decode('utf-8', errors='replace')
        else:
            text = raw
    except Exception as e:
        raise ValueError(f"Failed to read text file: {str(e)}")

    if not text.strip():
        raise ValueError("The text file is empty.")

    return clean_text(text)


def clean_text(text):
    """
    Clean and normalize extracted text.
    
    - Removes excessive whitespace
    - Removes page numbers and headers/footers artifacts
    - Normalizes line breaks
    - Strips non-printable characters
    """
    # Remove non-printable characters (except newlines and tabs)
    text = re.sub(r'[^\x20-\x7E\n\t]', ' ', text)

    # Remove standalone page numbers (e.g., "Page 1", "- 3 -", etc.)
    text = re.sub(r'\n\s*(?:Page\s*\d+|\-\s*\d+\s*\-|\d+\s*$)\s*\n', '\n', text, flags=re.IGNORECASE)

    # Collapse multiple blank lines into two
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Collapse multiple spaces into one
    text = re.sub(r'[ \t]{2,}', ' ', text)

    # Strip leading/trailing whitespace from each line
    lines = [line.strip() for line in text.split('\n')]
    text = '\n'.join(lines)

    return text.strip()


def get_text_stats(text):
    """
    Get basic statistics about the text.
    
    Returns:
        dict: Word count, sentence count, character count.
    """
    words = len(text.split())
    sentences = len(re.split(r'[.!?]+', text))
    characters = len(text)

    return {
        'words': words,
        'sentences': sentences,
        'characters': characters
    }
