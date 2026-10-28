"""Safe XML invoice extraction using defusedxml."""

import defusedxml.ElementTree as ET
from defusedxml import DefusedXmlException

from app.documents.validation import (
    MAX_PDF_BYTES,
    empty_fields,
    parse_item,
    validate_fields,
)

XML_TAGS = {
    "supplier": "Supplier",
    "series": "Series",
    "number": "Number",
    "date": "Date",
    "po": "PO",
}


def parse_xml(content: bytes) -> dict:
    """Parse a synthetic InvoiceIQ XML invoice safely (XXE-protected)."""
    fields = empty_fields()
    errors: list[str] = []
    if len(content) > MAX_PDF_BYTES:
        return {"fields": fields, "errors": ["Tệp XML vượt quá 5 MiB."]}
    try:
        root = ET.fromstring(content)
    except (ET.ParseError, DefusedXmlException, ValueError):
        return {
            "fields": fields,
            "errors": ["Không đọc được XML. Hãy kiểm tra lại tệp gốc."],
        }

    for key, tag in XML_TAGS.items():
        node = root.find(tag)
        if node is not None and node.text:
            fields[key] = node.text.strip()

    skus: set[str] = set()
    for idx, item_node in enumerate(root.findall("./Items/Item"), start=1):
        sku = (item_node.findtext("SKU") or "").strip()
        qty_raw = (item_node.findtext("Quantity") or "").strip()
        price_raw = (item_node.findtext("UnitPrice") or "").strip()
        parsed = parse_item(f"{sku} | {qty_raw} | {price_raw}", page=1)
        if not parsed:
            errors.append(f"Dòng hàng thứ {idx} trong XML không đúng mẫu.")
        elif parsed["sku"] in skus:
            errors.append(f"Trùng mã hàng {parsed['sku']} trong XML.")
        else:
            skus.add(parsed["sku"])
            fields["lines"].append(parsed)

    return validate_fields(fields, errors)
