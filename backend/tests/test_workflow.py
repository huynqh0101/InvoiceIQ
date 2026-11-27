from concurrent.futures import ThreadPoolExecutor

from app import worker
from app.db import connect


def test_lifecycle(api):
    case = api.post("/demo/cases", json={}).json()["id"]
    path = f"/cases/{case}/runs"
    url = api.post(path).json()["url"]
    assert worker.run_once()
    old = api.get(url).json()["result"]
    assert old["received"] == 950 and old["email_ref"] == "EMAIL-17"
    for added in [True, False]:
        assert api.post(f"/demo/cases/{case}/gr-03").json()["added"] is added
    new = api.post(path).json()["url"]
    assert worker.run_once()
    assert not api.get(url).json()["is_current"]
    assert api.get(url).json()["result"] == old
    assert api.get(new).json()["result"]["status"] == "matched"
    assert [row["result"]["received"] for row in api.get(path).json()] == [950, 1000]


def test_parallel_claim_and_stale_token(api):
    case = api.post("/demo/cases", json={"quantity": 950}).json()["id"]
    with ThreadPoolExecutor(2) as pool:
        urls = list(
            pool.map(lambda _: api.post(f"/cases/{case}/runs").json()["url"], range(2))
        )
        assert urls[0] == urls[1]
        claims = list(pool.map(lambda _: worker.claim(), range(2)))
    assert claims.count(None) == 1
    first = next(c for c in claims if c)
    with connect() as db:
        db.execute(
            "UPDATE jobs SET lease_until=now()-interval '1 second' WHERE run_id=%s",
            (first["run_id"],),
        )
    assert worker.run_once()
    assert not worker.store(first, {"received": 0}, "done")
    assert api.get(urls[0]).json()["result"]["remaining"] == 50
