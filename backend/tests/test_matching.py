from app.matching import add_explanation, reconcile


def sample(qty=1000, email=True):
    return {
        "ordered": 1000,
        "quantity": qty,
        "unit_price": 2000000,
        "po_price": 2000000,
        "email": email,
        "receipts": {"GR-01": 600, "GR-02": 350},
    }


def test_short_and_email_is_only_a_forecast():
    data = sample()
    result = reconcile(data)
    assert result["difference_vnd"] == 100000000
    assert result["received"] == 950 and result["status"] == "review"
    assert add_explanation(data, result)["email_ref"] == "EMAIL-17"
    assert add_explanation(sample(email=False), result)["email_ref"] is None


def test_partial_order_and_full_delivery_skip_agent():
    for qty in (950, 1000):
        data = sample(qty)
        if qty == 1000:
            data["receipts"]["GR-03"] = 50
        result = reconcile(data)
        assert result["status"] == "matched"
        assert result["remaining"] == 1000 - qty
        assert not result["agent_used"]


def test_missing_source_is_unknown():
    result = reconcile({**sample(), "receipts": {}})
    assert result["received"] is None and result["difference_vnd"] is None


def test_price_and_quantity_do_not_cancel():
    data = dict(sample(1000), unit_price=1900000)
    result = reconcile(data)
    assert result["difference_vnd"] == 0
    assert result["status"] == "review"
