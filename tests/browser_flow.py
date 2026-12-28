"""Optional real-browser check. Requires playwright and a Chromium installation."""
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright


def verify_agent(page, token):
    headers = {"Authorization": "Bearer " + token, "Idempotency-Key": "browser-check"}
    body = {"task": "Send a shipping update", "tool": "mail.send",
            "text": "Shipping update for the team", "to": "ops@example.test"}
    with httpx.Client(base_url="http://127.0.0.1:18765", headers=headers, trust_env=False) as client:
        receipt = client.post("/v1/calls", json=body).raise_for_status().json()
        assert client.post("/v1/calls", json=body).json() == receipt
        key = receipt["id"]
        page.locator("[data-page=approvals]").click()
        page.locator("#queue .stamp", has_text="Agent API").wait_for()
        page.locator("#queue .primary").click()
        page.locator("#events .approved").first.wait_for()
        assert client.get("/v1/calls/" + key).json()["status"] == "approved"

    page.locator("#source-filter").select_option("agent")
    assert page.locator("#events .event").count() == 2
    page.locator("#filter").select_option("approved")
    assert page.locator("#events .event").count() == 1
    page.locator("#events button").click()
    assert page.locator("#request-id").input_value() == key
    assert page.locator("#events .pending").count() == 1
    page.locator("#request-id").fill(key[:10].upper())
    assert page.locator("#events .event").count() == 2
    page.locator("#source-filter").select_option("simulator")
    page.get_by_text("No matching events.").wait_for()
    page.locator("#clear").click()
    assert page.locator("#events .event").count() == 10
    page.screenshot(path="artifacts/audit.png", full_page=True)


def verify(url, token):
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        page = browser.new_page(viewport={"width": 1350, "height": 924})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.set_default_timeout(8000)
        outcomes = ["Executed", "Blocked", "Approval needed", "Approval needed", "Blocked", "Blocked"]
        for index, outcome in enumerate(outcomes):
            page.locator("#presets button").nth(index).click()
            page.locator("#run").click()
            page.get_by_role("heading", name=outcome, exact=True).wait_for()
            if index == 2:
                page.screenshot(path="artifacts/desktop.png", full_page=True)
        page.locator("[data-page=approvals]").click()
        page.locator("#queue .outline").first.click()
        page.locator("#events .rejected").first.wait_for()
        page.locator("[data-page=approvals]").click()
        page.locator("#queue .primary").first.click()
        page.locator("#events .approved").first.wait_for()
        verify_agent(page, token)
        page.locator("#filter").select_option(label="blocked")
        assert page.locator("#events .blocked").count() == 3
        with page.expect_download() as download:
            page.locator("#download").click()
        assert download.value.suggested_filename == "aegis-audit.json"
        events = json.loads(download.value.path().read_text())
        assert len(events) == 10
        assert all("output" not in event and "call" not in event for event in events)
        assert "browser-check" not in json.dumps(events)
        page.locator("#clear").click()
        page.locator("[data-page=analytics]").click()
        assert page.locator("#total-calls").inner_text() == "7"
        assert page.locator("#total-held").inner_text() == "3"
        assert page.locator("#total-blocks").inner_text() == "3"
        assert page.locator("#total-waiting").inner_text() == "0"
        page.screenshot(path="artifacts/analytics.png", full_page=True)
        page.locator("#risk-source").select_option("agent")
        assert page.locator("#total-calls").inner_text() == "1"
        page.locator("#outcomes button").first.click()
        assert page.locator("#events .event").count() == 1
        assert page.locator("#events .approved").count() == 1
        page.locator("#clear").click()
        page.locator("[data-page=analytics]").click()
        page.locator("#risk-source").select_option("")
        page.locator("#view-queue").click()
        page.locator("#queue").get_by_text("No pending requests.").wait_for()
        page.set_viewport_size({"width": 375, "height": 800})
        for tab in ["history", "approvals", "analytics", "simulator"]:
            page.locator(f"[data-page={tab}]").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), tab
            if tab == "analytics":
                page.screenshot(path="artifacts/analytics-mobile.png", full_page=True)
            if tab == "history":
                page.screenshot(path="artifacts/audit-mobile.png", full_page=True)
        page.screenshot(path="artifacts/mobile.png", full_page=True)
        page.get_by_role("button", name="Hindi context").click()
        page.locator("#run").click()
        page.get_by_role("heading", name="Blocked", exact=True).wait_for()
        page.locator("[data-page=analytics]").click()
        assert page.locator("#total-blocks").inner_text() == "4"
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    Path("artifacts").mkdir(exist_ok=True)
    support = secrets.token_urlsafe(32)
    server = subprocess.Popen([sys.executable, "-m", "aegis", "serve", "--no-browser", "--port", "18765"],
                              env={**os.environ, "AEGIS_SUPPORT_TOKEN": support},
                              stderr=subprocess.PIPE, text=True)
    try:
        for line in server.stderr:
            match = re.search(r"http://127.0.0.1:18765/\S+", line)
            if match:
                verify(match[0], support)
                print("Simulator, agent retry, reviews, audit filters, export and mobile widths passed.")
                break
        else:
            raise RuntimeError("Gateway startup failed")
    finally:
        server.terminate()
        server.wait(timeout=10)
