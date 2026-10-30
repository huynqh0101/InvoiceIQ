from io import BytesIO

import pytest
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from app.documents import parse_pdf, sample_pdf

HEADER = [
    "Supplier: SUP-001",
    "Series: AA26",
    "Invoice: INV-125",
    "Date: 2026-12-20",
    "PO: PO-1024",
]
ITEM = "Item: M01 | 1000 | 2000000"


def make_pdf(*pages):
    stream = BytesIO()
    canvas = Canvas(stream)
    for lines in pages:
        for index, line in enumerate(lines):
            canvas.drawString(60, 700 - index * 20, line)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def test_sample_is_stable_for_repeated_uploads():
    content = sample_pdf()
    assert content == sample_pdf()
    assert parse_pdf(content) == {
        "errors": [],
        "fields": {
            "supplier": "SUP-001",
            "number": "INV-125",
            "series": "AA26",
            "date": "2026-12-20",
            "po": "PO-1024",
            "lines": [
                {"sku": "M01", "quantity": 1000, "unit_price": 2000000, "page": 1}
            ],
        },
    }


def test_multi_page_and_page_attribution():
    parsed = parse_pdf(make_pdf([*HEADER, ITEM], ["Item: M02 | 5 | 18000"]))
    assert not parsed["errors"]
    assert parsed["fields"]["lines"][1] == {
        "sku": "M02",
        "quantity": 5,
        "unit_price": 18000,
        "page": 2,
    }


def test_missing_series_keeps_partial_fields():
    result = parse_pdf(sample_pdf(series=""))
    assert "ký hiệu" in " ".join(result["errors"]).lower()
    assert result["fields"]["number"] == "INV-125"


@pytest.mark.parametrize(
    "extra",
    [
        "Series: DIFFERENT",
        ITEM,
        "Item: M02 | 1.5 | 123",
        "Item: M02 | 0 | 100",
        "Item: M02 | 2 | -40",
        "Item: no quantities",
    ],
)
def test_invalid_or_ambiguous_items_require_review(extra):
    assert parse_pdf(make_pdf([*HEADER, ITEM, extra]))["errors"]


def test_invalid_date():
    fields = [*HEADER]
    fields[3] = "Date: 2026-02-29"
    assert parse_pdf(make_pdf([*fields, ITEM]))["errors"]


def test_missing_or_mixed_text_requires_manual_review():
    for content in (make_pdf([]), make_pdf([*HEADER, ITEM], [])):
        assert "văn bản" in " ".join(parse_pdf(content)["errors"])


def test_encrypted_or_broken_document_requires_review():
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=600)
    writer.encrypt("sample")
    buffer = BytesIO()
    writer.write(buffer)
    for data in [b"", b"invalid", b"%PDF-1.4\n", buffer.getvalue()]:
        assert parse_pdf(data)["errors"]
