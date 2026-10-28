"""Document intake package: PDF/XML parsing, rendering, and synthetic samples."""

from app.documents.pdf import parse_pdf, render_pdf_page
from app.documents.samples import sample_pdf, sample_xml
from app.documents.validation import MAX_PAGES, MAX_PDF_BYTES, empty_fields
from app.documents.xml import parse_xml


def parse_document(content: bytes) -> dict:
    """Dispatch PDF or XML extraction based on file signature."""
    if content.startswith(b"%PDF-"):
        return {**parse_pdf(content), "media_type": "application/pdf"}
    if content.lstrip().startswith(b"<"):
        return {**parse_xml(content), "media_type": "application/xml"}
    return {
        "fields": empty_fields(),
        "errors": ["Chỉ hỗ trợ tệp PDF hoặc XML theo mẫu InvoiceIQ."],
        "media_type": "application/octet-stream",
    }


__all__ = [
    "MAX_PAGES",
    "MAX_PDF_BYTES",
    "parse_document",
    "parse_pdf",
    "parse_xml",
    "render_pdf_page",
    "sample_pdf",
    "sample_xml",
]
