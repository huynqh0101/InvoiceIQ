"""Single-line MVP. All amounts are pre-tax integer VND."""


def investigate_demo(data):
    if data["email"]:
        return {
            "email_ref": "EMAIL-17",
            "note": "Dự kiến giao bổ sung ngày 25/12. Cần xác minh với kho.",
        }
    return {"email_ref": None, "note": "Chưa rõ nguyên nhân. Cần xác minh với kho."}


def reconcile(data):
    q, p = data["quantity"], data["ordered"]
    a, b = data["unit_price"], data["po_price"]
    receipts = data["receipts"]
    r = sum(receipts.values()) if receipts else None
    matched = r is not None and q == r and q <= p and a == b
    if a != b:
        po_match = "price_mismatch"
    elif q > p:
        po_match = "over_ordered"
    elif q < p:
        po_match = "partial"
    else:
        po_match = "matched"

    if r is None:
        gr_match = "missing_receipt"
    elif q == r:
        gr_match = "matched"
    elif q > r:
        gr_match = "short"
    else:
        gr_match = "over"

    result = {
        "status": "missing_receipt"
        if r is None
        else "matched"
        if matched
        else "review",
        "po_match": po_match,
        "gr_match": gr_match,
        "received": r,
        "remaining": p - r if r is not None else None,
        "difference_qty": q - r if r is not None else None,
        "difference_vnd": q * a - r * b if r is not None else None,
        "price_delta": a - b,
        "receipt_refs": sorted(receipts),
        "agent_used": False,
    }
    return result


def add_explanation(data, result):
    if result["status"] == "review":
        return {**result, "agent_used": True, **investigate_demo(data)}
    return result
