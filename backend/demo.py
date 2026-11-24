"""Run against the local API with a separate worker process."""

import json
import time
from urllib.request import Request, urlopen


def request(path, method="GET", payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(
        "http://127.0.0.1:8125" + path,
        method=method,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def main():
    case = request("/demo/cases", "POST", {})["id"]
    path = f"/cases/{case}/runs"
    for version in (1, 2):
        if version == 2:
            request(f"/demo/cases/{case}/gr-03", "POST")
        url = request(path, "POST")["url"]
        for _ in range(60):
            run = request(url)
            if run["job_status"] == "failed":
                raise RuntimeError(url)
            if run["job_status"] == "done":
                break
            time.sleep(0.25)
        else:
            raise TimeoutError("Check that the worker is running")
        result = run["result"]
        print(
            f"INV-125 v{version}: {result['received']}/1000 | {result['difference_vnd']:,} VND | {result['status']}"
        )
    print("History: http://127.0.0.1:8125" + path)


if __name__ == "__main__":
    main()
