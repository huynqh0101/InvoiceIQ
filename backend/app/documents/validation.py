"""Shared validation rules for InvoiceIQ PDF and XML invoice parsers."""

import re
from datetime import date

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PAGES = 20
LABELS = {
    "supplier": ("supplier", "mã nhà cung cấp"),
    "series": ("series", "ký hiệu hóa đơn"),
    "invoice": ("number", "số hóa đơn"),
    "date": ("date", "ngày lập"),
    "po": ("po", "mã đơn hàng"),
}
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,63}")


def empty_fields() -> dict:
    fields = {key: "" for key, _ in LABELS.values()}
    fields["lines"] = []
    return fields


def parse_item(raw: str, page: int) -> dict | None:
    cells = [cell.strip() for cell in raw.split("|")]
    if len(cells) != 3 or not CODE.fullmatch(cells[0]):
        return None
    if not all(re.fullmatch(r"[0-9]{1,18}", value) for value in cells[1:]):
        return None
    quantity, price = map(int, cells[1:])
    if quantity == 0 or quantity * price > 2**63 - 1:
        return None
    return {"sku": cells[0], "quantity": quantity, "unit_price": price, "page": page}


def validate_fields(fields: dict, errors: list[str]) -> dict:
    for key, title in LABELS.values():
        value = fields[key]
        if not value:
            errors.append(f"Thiếu {title}.")
        elif key == "date":
            try:
                fields[key] = date.fromisoformat(value).isoformat()
            except ValueError:
                errors.append("Ngày lập không hợp lệ. Dùng định dạng YYYY-MM-DD.")
        elif not CODE.fullmatch(value):
            errors.append(f"Giá trị {title} không hợp lệ.")
    if not fields["lines"]:
        errors.append("Không tìm thấy dòng hàng theo mẫu InvoiceIQ.")
    return {"fields": fields, "errors": errors}
