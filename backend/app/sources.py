"""Synthetic ERP contracts and point-in-time receipts for the local workshop."""

from app.matching import reconcile

CATALOG = {
    "PO-1024": {"M01": (1000, 2000000, {"GR-01": 600, "GR-02": 350})},
    "PO-PAIR": {"M01": (1, 2000000, {"GR-10": 1}), "M02": (1, 1000000, {"GR-11": 1})},
    "PO-EMPTY": {"M01": (1000, 2000000, {})},
    "PO-TIMEOUT": {"M01": (1000, 2000000, {})},
}


def snapshot(case, memory=None):
    f = case["fields"]
    order = CATALOG.get(f["po"], {})
    if f["supplier"] != "SUP-001" or set(order) != {line["sku"] for line in f["lines"]}:
        return None
    lines = []
    for item in f["lines"]:
        ordered, price, receipts = order[item["sku"]]
        if f["po"] == "PO-1024" and case["received_extra"]:
            receipts = {**receipts, "GR-03": 50}
        lines.append(
            {**item, "ordered": ordered, "po_price": price, "receipts": receipts}
        )
    mail = f["po"] == "PO-1024" and not case["received_extra"]
    return {
        **f,
        "lines": lines,
        "email": mail,
        "invoice": f["number"],
        "rule_version": "1",
        "memory": list(memory or []),
        "emails": [
            {
                "id": "EMAIL-17",
                "text": "Dự kiến giao bổ sung 50 màn hình M01 ngày 25/12.",
            }
        ]
        if mail
        else [],
        "policies": [
            {"id": "POL-01", "text": "Chỉ phiếu nhập kho xác nhận hàng đã nhập."}
        ],
    }


def match_all(data):
    lines = []
    for item in data["lines"]:
        line = {**reconcile(item), "sku": item["sku"]}
        if data["po"] == "PO-TIMEOUT":
            line["status"] = "timeout"
            line["gr_match"] = "timeout"
        lines.append(line)
    statuses = {line["status"] for line in lines}
    status = next(
        s for s in ("timeout", "missing_receipt", "review", "matched") if s in statuses
    )
    return {"lines": lines, "status": status, "agent_used": False}
