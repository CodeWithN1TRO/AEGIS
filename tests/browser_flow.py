"""Optional real-browser check. Requires playwright and a Chromium installation."""
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def verify(url):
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
        page.locator("#filter").select_option(label="blocked")
        assert page.locator("#events .blocked").count() == 3
        with page.expect_download() as download:
            page.locator("#download").click()
        assert download.value.suggested_filename == "aegis-audit.json"
        page.set_viewport_size({"width": 375, "height": 800})
        for tab in ["history", "approvals", "simulator"]:
            page.locator(f"[data-page={tab}]").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), tab
        page.screenshot(path="artifacts/mobile.png", full_page=True)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    Path("artifacts").mkdir(exist_ok=True)
    server = subprocess.Popen([sys.executable, "-m", "aegis", "serve", "--no-browser", "--port", "18765"],
                              stderr=subprocess.PIPE, text=True)
    try:
        for line in server.stderr:
            match = re.search(r"http://127.0.0.1:18765/\S+", line)
            if match:
                verify(match[0])
                print("All six scenarios, approval, rejection, export and mobile widths passed.")
                break
        else:
            raise RuntimeError("Gateway startup failed")
    finally:
        server.terminate()
        server.wait(timeout=10)
