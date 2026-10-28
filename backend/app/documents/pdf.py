"""PDF text extraction and page rendering."""

from io import BytesIO

import pypdfium2 as pdfium
from pypdf import PdfReader

from app.documents.validation import (
    LABELS,
    MAX_PAGES,
    MAX_PDF_BYTES,
    empty_fields,
    parse_item,
    validate_fields,
)


def _extract_pages(content: bytes) -> list[str]:
    if len(content) > MAX_PDF_BYTES:
        raise ValueError("PDF vượt quá 5 MiB.")
    if not content.startswith(b"%PDF-"):
        raise ValueError("Tệp không phải PDF.")
    try:
        reader = PdfReader(BytesIO(content))
        encrypted = reader.is_encrypted
        if not encrypted and 1 <= len(reader.pages) <= MAX_PAGES:
            return [page.extract_text() for page in reader.pages]
    except Exception as exc:
        # Never leak arbitrary PDF parser internals to API clients.
        raise ValueError("Không đọc được PDF. Hãy kiểm tra lại tệp gốc.") from exc
    if encrypted:
        raise ValueError("Tệp PDF được mã hóa.")
    raise ValueError(f"PDF phải có từ 1 đến {MAX_PAGES} trang.")


def parse_pdf(content: bytes) -> dict:
    """Keep readable fields for correction, blocking auto-processing on any error."""
    fields = empty_fields()
    errors: list[str] = []
    try:
        pages = _extract_pages(content)
    except ValueError as exc:
        return {"fields": fields, "errors": [str(exc)]}

    seen: set[str] = set()
    skus: set[str] = set()
    for page, text in enumerate(pages, start=1):
        if not text.strip():
            errors.append(f"Trang {page} không có lớp văn bản. Cần kiểm tra thủ công.")
            continue
        for line in text.splitlines():
            label, _, value = line.partition(":")
            label, value = label.strip().lower(), value.strip()
            if label == "item":
                item = parse_item(value, page)
                if not item:
                    errors.append(f"Dòng hàng trên trang {page} không đúng mẫu.")
                elif item["sku"] in skus:
                    errors.append(f"Trùng mã hàng {item['sku']} trên trang {page}.")
                else:
                    skus.add(item["sku"])
                    fields["lines"].append(item)
            elif label in LABELS:
                key, title = LABELS[label]
                if key in seen:
                    errors.append(f"Trùng trường {title} trên trang {page}.")
                    continue
                seen.add(key)
                fields[key] = value

    return validate_fields(fields, errors)


def render_pdf_page(content: bytes, page_index: int = 0, scale: float = 1.5) -> bytes:
    """Render one PDF page to PNG bytes for preview or future vision workflows."""
    if len(content) > MAX_PDF_BYTES or not content.startswith(b"%PDF-"):
        raise ValueError("Tệp PDF không hợp lệ.")
    doc = pdfium.PdfDocument(content)
    try:
        if not (0 <= page_index < min(len(doc), MAX_PAGES)):
            raise ValueError("Trang PDF không tồn tại.")
        page = doc[page_index]
        try:
            image = page.render(scale=scale).to_pil()
            out = BytesIO()
            image.save(out, format="PNG")
            return out.getvalue()
        finally:
            page.close()
    finally:
        doc.close()
