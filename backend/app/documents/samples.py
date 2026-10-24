"""Deterministic synthetic PDF and XML invoice generators for local demos and tests."""

from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


def sample_xml(
    *,
    quantity: int = 1000,
    number: str = "INV-125",
    series: str = "AA26",
    unit_price: int = 2000000,
    sku: str = "M01",
    supplier: str = "SUP-001",
    po: str = "PO-1024",
    issue_date: str = "2026-12-20",
) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Invoice>\n"
        f"  <Supplier>{xml_escape(supplier)}</Supplier>\n"
        f"  <Series>{xml_escape(series)}</Series>\n"
        f"  <Number>{xml_escape(number)}</Number>\n"
        f"  <Date>{xml_escape(issue_date)}</Date>\n"
        f"  <PO>{xml_escape(po)}</PO>\n"
        "  <Items>\n"
        "    <Item>\n"
        f"      <SKU>{xml_escape(sku)}</SKU>\n"
        f"      <Quantity>{quantity}</Quantity>\n"
        f"      <UnitPrice>{unit_price}</UnitPrice>\n"
        "    </Item>\n"
        "  </Items>\n"
        "</Invoice>\n"
    ).encode()


def sample_pdf(
    *,
    quantity: int = 1000,
    number: str = "INV-125",
    series: str = "AA26",
    unit_price: int = 2000000,
    sku: str = "M01",
    supplier: str = "SUP-001",
) -> bytes:
    """Return invariant PDF bytes for the same synthetic scenario."""
    output = BytesIO()
    pdf = Canvas(output, pagesize=A4, invariant=1)
    pdf.setTitle("InvoiceIQ - Sample invoice")
    ink, teal = HexColor("#153249"), HexColor("#07786B")
    pdf.setFillColor(ink)
    pdf.rect(0, 674, A4[0], 168, fill=1, stroke=0)
    pdf.setFillColor(HexColor("#85E6CE"))
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 790, "InvoiceIQ   /   SAMPLE DOCUMENT")
    pdf.setFillColor(HexColor("#FFFFFF"))
    pdf.setFont("Helvetica-Bold", 29)
    pdf.drawString(50, 723, f"Invoice: {number}")
    pdf.setFillColor(ink)
    pdf.setFont("Helvetica", 14)
    for y, line in enumerate(
        (
            f"Supplier: {supplier}",
            f"Series: {series}",
            "Date: 2026-12-20",
            "PO: PO-1024",
        )
    ):
        pdf.drawString(50, 618 - 28 * y, line)
    pdf.setFillColor(teal)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, 454, "SKU    |    QUANTITY    |    UNIT PRICE (VND)")
    pdf.setFillColor(ink)
    pdf.setFont("Courier", 15)
    pdf.drawString(50, 420, f"Item: {sku} | {quantity} | {unit_price}")
    pdf.setStrokeColor(teal)
    pdf.line(50, 392, 545, 392)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(50, 353, "Total before tax")
    pdf.drawRightString(545, 353, f"{quantity * unit_price:,} VND")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, 61, "Synthetic data for reconciliation tests only.")
    pdf.drawRightString(545, 61, "1 / 1")
    pdf.save()
    return output.getvalue()
