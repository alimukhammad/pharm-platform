"""Open the self-contained file preview in Chromium (no server or credentials)."""
import os
import sys
from pathlib import Path
from navigation import navigate_to
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    options = {"headless": True, "args": ["--no-sandbox"]}
    if os.getenv("CHROMIUM_EXECUTABLE"):
        options["executable_path"] = os.environ["CHROMIUM_EXECUTABLE"]
    browser = p.chromium.launch(**options)
    page = browser.new_page(viewport={"width": 1440, "height": 1080})
    errors, http_requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: http_requests.append(r.url) if r.url.startswith("http") else None)
    page.goto(Path(sys.argv[1]).resolve().as_uri())
    expect(page.get_by_test_id("demo-dashboard")).to_be_visible()
    expect(page.locator("[data-map-region]")).to_have_count(14)
    expect(page.locator(".map-details")).to_contain_text("No regional evidence")
    page.get_by_role("button", name="Evidence quality", exact=False).click()
    expect(page.get_by_test_id("decision-detail")).to_contain_text("effective date prevents")
    page.get_by_role("button", name="Explore chart evidence").click()
    expect(page.locator("#quality-evidence")).to_be_focused()
    page.get_by_label("Select region").select_option("UZ-SA")
    expect(page.locator(".map-details")).to_contain_text("Samarkand")
    page.get_by_role("button", name="kg", exact=True).click()
    expect(page.locator(".trade-chart-top")).to_contain_text("34M kg")
    expect(page.get_by_label("Role token")).to_be_disabled()
    navigate_to(page, 'PharmaGuard')
    expect(page.get_by_role("status")).to_contain_text("Offline demo: run the full application")
    assert not errors and not http_requests, (errors, http_requests)
    browser.close()
    print("PASS: file-only demo, charts, geography, no network requests, protected modules disabled, no runtime errors.")
