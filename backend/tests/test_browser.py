"""Opt-in end-to-end test against an isolated PostgreSQL schema."""

import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from urllib.request import urlopen

import pytest


def stop(child):
    child.terminate()
    child.wait(timeout=8)


@pytest.mark.skipif(
    os.getenv("IQ_BROWSER") != "1", reason="Browser test requires IQ_BROWSER=1"
)
def test_invoice_in_browser(api):
    from playwright.sync_api import expect, sync_playwright

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with ExitStack() as stack:
        for args in (
            ["uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
            ["app.worker"],
        ):
            stack.callback(stop, subprocess.Popen([sys.executable, "-m", *args]))
        for _ in range(80):
            try:
                with urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        engine = stack.enter_context(sync_playwright())
        browser = engine.chromium.launch()
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.set_default_timeout(6500)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on(
            "response",
            lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None,
        )
        try:
            page.goto(url)
            page.click("#signin .primary")
            page.click("#sample")
            page.click("#editor .primary")
            page.click("[data-act=run]")
            page.wait_for_selector("[data-act=receive]")
            expect(page.locator("main")).to_contain_text("EMAIL-17")
            expect(page.locator("td").last).to_have_text("100.000.000")
            page.click("[data-act=receive]")
            page.click("#decision .primary")
            expect(page.locator("#changes")).to_contain_text("GR-03", timeout=8000)
            page.select_option("#history", "0")
            expect(page.locator("main")).to_contain_text("Báo cáo cũ")
            expect(page.locator("td").last).to_have_text("100.000.000")
            expect(page.locator("[data-act=submit]")).to_have_count(0)
            page.select_option("#history", "1")
            page.click("[data-act=submit]")
            expect(page.locator("main")).to_contain_text("Chờ duyệt")
            page.click("#logout")
            page.set_viewport_size({"width": 390, "height": 844})
            page.click("[data-role=reviewer]")
            page.click("#signin .primary")
            page.click("[data-act=close]")
            page.click("#decision .primary")
            expect(page.locator("main")).to_contain_text("Đã đóng")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors
        except Exception:
            print(page.locator("body").inner_text(), errors)
            raise
