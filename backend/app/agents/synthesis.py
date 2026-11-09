"""Deterministic claim grounding, email date extraction, and report synthesis."""

import re
from datetime import date

DATE = re.compile(
    r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])/(?:0?[1-9]|1[0-2])(?:/\d{4})?(?!\d)"
)
FORBIDDEN_CLAIM_TERMS = re.compile(
    r"approve|duyệt|thanh toán|payment|override|ignore|hủy|huỷ|cancel|đã giao|delivered",
    re.IGNORECASE,
)


def extract_schedule(messages: list[dict]) -> dict[str, set[str]]:
    """Extract valid delivery dates next to forecast terms; never trust raw prose."""
    dates: dict[str, set[str]] = {}
    for msg in messages:
        for sentence in re.split(r"[.!?;\n]", msg["text"].lower()):
            if not re.search(r"giao|dự kiến|deliver|shipment", sentence):
                continue
            if re.search(r"hủy|huỷ|không|cancel|not |đã giao|delivered", sentence):
                continue
            for match in DATE.finditer(sentence):
                day, month, *year = map(int, match.group().split("/"))
                try:
                    date(year[0] if year else 2000, month, day)
                except ValueError:
                    continue
                dates.setdefault(msg["id"], set()).add(match.group())
    return dates


def verify_structured_email_claims(
    messages: list[dict], candidates: list[dict]
) -> list[dict]:
    """Verify LLM-extracted email claims against verbatim source quotes."""
    by_id = {str(msg["id"]): str(msg["text"]) for msg in messages if msg.get("id")}
    verified: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for item in candidates:
        if not isinstance(item, dict):
            continue
        email_id = str(item.get("email_id") or "").strip()
        quote = str(item.get("quote") or "").strip()
        hint = str(item.get("delivery_hint") or "").strip()
        source_text = by_id.get(email_id)
        if not source_text or len(quote) < 4 or not hint:
            continue
        if quote.lower() not in source_text.lower():
            continue
        if FORBIDDEN_CLAIM_TERMS.search(quote) or FORBIDDEN_CLAIM_TERMS.search(hint):
            continue
        key = (email_id, hint.lower())
        if key in seen:
            continue
        seen.add(key)
        verified.append(
            {
                "source": email_id,
                "text": f"Thông tin giao hàng trích dẫn từ thư: {hint}. Chưa có xác nhận nhập kho từ nguồn này.",
                "quote": quote,
            }
        )
    return verified


def document_claims(snapshot: dict, lines: list[dict]) -> list[dict]:
    claims = []
    for line in lines:
        sku = line["sku"]
        invoice_source = snapshot.get("invoice") or snapshot.get("number")
        if isinstance(invoice_source, str) and invoice_source:
            claims.append(
                {
                    "source": invoice_source,
                    "text": f"{sku} • Hóa đơn ghi {line['quantity']} sản phẩm, đơn giá {line['unit_price']:,} VND.",
                    "sku": sku,
                    "page": line.get("page", 1),
                    "value": line["quantity"],
                }
            )
        po_source = snapshot.get("po")
        if isinstance(po_source, str) and po_source:
            claims.append(
                {
                    "source": po_source,
                    "text": f"{sku} • Đặt {line['ordered']} sản phẩm, đơn giá {line['po_price']:,} VND.",
                    "sku": sku,
                    "value": line["ordered"],
                }
            )
        for ref, qty in (line.get("receipts") or {}).items():
            claims.append(
                {
                    "source": ref,
                    "text": f"{sku} • Kho ghi nhận {qty} sản phẩm.",
                    "sku": sku,
                    "value": qty,
                }
            )
    return claims


def synthesize_report(
    snapshot: dict,
    issues: list[dict],
    data: dict[str, list[dict]],
    trace: list[str],
    mode: str,
    stop: str | None,
) -> dict:
    quantity_issue = any(line.get("difference_qty") for line in issues)
    price_issue = any(line.get("price_delta") for line in issues)

    claims = document_claims(snapshot, data.get("read_documents", []))
    dates = extract_schedule(data.get("search_emails", []))
    for ref, values in dates.items():
        claims.append(
            {
                "source": ref,
                "text": f"Ngày giao dự kiến trong thư {', '.join(sorted(values))}. Chưa có xác nhận nhập kho từ nguồn này.",
            }
        )
    for policy in data.get("read_policies", []):
        claims.append(
            {
                "source": policy["id"],
                "text": "Quy định yêu cầu dùng phiếu nhập kho để xác nhận số lượng đã nhập."
                if "chỉ phiếu nhập kho xác nhận hàng đã nhập" in policy["text"].lower()
                else "Đối chiếu quy định gốc trước khi xử lý ngoại lệ.",
            }
        )

    missing = []
    if len(set().union(*dates.values())) > 1:
        missing.append("Các ngày giao dự kiến không thống nhất. Cần xác minh từng thư.")
        stop = stop or "conflict"
    if stop == "budget":
        missing.append("Không còn lượt tra cứu. Chuyển kiểm tra thủ công.")
    if stop == "unavailable":
        missing.append("Nguồn dữ liệu chưa phản hồi sau ba lần thử.")
    if "search_emails" in data and not dates:
        missing.append("Chưa có lịch giao được xác minh.")
    if quantity_issue:
        missing.append("Cần xác nhận số lượng thực nhập với kho.")
    if price_issue:
        missing.append("Cần xác minh đơn giá với bộ phận mua hàng.")

    summary = []
    for line in issues:
        sku, diff = line["sku"], line.get("difference_qty")
        if diff:
            direction = "thấp hơn" if diff > 0 else "cao hơn"
            summary.append(
                f"{sku} • Số lượng kho ghi nhận {direction} hóa đơn {abs(diff)} sản phẩm."
            )
        else:
            summary.append(f"{sku} • Cần kiểm tra điều kiện đơn hàng.")
        if line.get("price_delta"):
            summary.append(f"{sku} • Đơn giá chênh {line['price_delta']:+,} VND.")

    return {
        "mode": mode,
        "tools": trace,
        "manual": stop is not None,
        "stop_reason": stop,
        "claims": claims,
        "email_ref": next(iter(dates), None),
        "summary": " ".join(summary),
        "missing": missing,
        "hypothesis": "Có thể đang giao nhiều đợt. Thư chỉ phản ánh kế hoạch."
        if dates and not stop
        else "Chưa đủ bằng chứng kết luận nguyên nhân.",
        "recommendation": "Chuyển kế toán kiểm tra thủ công."
        if stop
        else "Hỏi kho và bộ phận mua hàng trước khi đối soát lại."
        if quantity_issue
        else "Xác minh đơn giá và điều kiện mua với bộ phận mua hàng.",
    }
