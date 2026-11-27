"""
document_parser.py — Extract plain text from uploaded PDF and DOCX files.
Returns a single string of extracted text (max ~15,000 chars to stay within
Claude context limits). Caller passes the file stream directly.
"""
import io


def extract_text(file_stream, filename: str) -> str:
    """
    Extract plain text from a PDF or DOCX file stream.
    Returns the extracted text string (stripped, max 15000 chars).
    Raises ValueError for unsupported file types.
    """
    fname = filename.lower()

    if fname.endswith('.pdf'):
        return _extract_pdf(file_stream)
    elif fname.endswith('.docx'):
        return _extract_docx(file_stream)
    else:
        raise ValueError(f'Unsupported file type: {filename}. Upload a PDF or DOCX.')


def _extract_pdf(file_stream) -> str:
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(file_stream)
        parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(text.strip())
        combined = '\n\n'.join(parts)
        return combined[:15000]
    except Exception as e:
        raise ValueError(f'Could not read PDF: {e}')


def _extract_docx(file_stream) -> str:
    try:
        from docx import Document
        doc = Document(file_stream)
        parts = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
        combined = '\n\n'.join(parts)
        return combined[:15000]
    except Exception as e:
        raise ValueError(f'Could not read DOCX: {e}')
