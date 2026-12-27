"""Run separately against a local Streamlit server with Chrome installed."""

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path("docs/screens")
root.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        headless=True,
    )
    p = browser.new_page(viewport={"width": 1440, "height": 1080})
    p.set_default_timeout(45000)
    start = time.monotonic()
    p.goto(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8517")
    p.get_by_text("Delivery comparison", exact=True).wait_for()
    print("First overview seconds", round(time.monotonic() - start, 2))
    for i, (title, marker) in enumerate(
        [
            ("Executive overview", "Weekly orders"),
            ("Unit economics", "Store detail"),
            ("Experiment lab", "Eight-week effects"),
            ("Customers", "Share active"),
            ("Forecast & scenarios", "What would close"),
            ("Quality & answers", "Cleaning reconciliation"),
            ("Ask the data", "Check answer"),
        ]
    ):
        if i:
            p.locator('[data-testid="stSidebar"]').get_by_text(
                title, exact=True
            ).click()
        p.locator("h1").filter(has_text=title).wait_for()
        p.get_by_text(marker, exact=False).first.wait_for()
        p.wait_for_timeout(1100)
        assert not p.locator('[data-testid="stException"]').count()
        if i <= 4:
            p.locator(".js-plotly-plot").first.wait_for(state="visible")
        if i == 0:
            for value in ("29,343", "-₹21.52", "85.72%"):
                p.get_by_text(value, exact=True).first.wait_for()
        if i == 1:
            p.get_by_text("What if everyone paid", exact=False).first.wait_for()
        if i == 5:
            for value in ("316,981", "Night -21.52 / Day 97.17", "14.855%"):
                p.get_by_text(value, exact=False).first.wait_for()
        if i == 4:
            p.get_by_text("Model comparison and daily forecast", exact=True).click()
        if i in (0, 1, 4, 5):
            with p.expect_download() as d:
                p.locator('[data-testid="stDownloadButton"] button').first.click()
            size = d.value.path().stat().st_size
            print("download", d.value.suggested_filename, size)
            assert size > 200
            p.wait_for_timeout(650)
        if i == 6:
            p.get_by_text("Check answer", exact=True).click()
            p.get_by_text(
                "Night CM / order, lowest first", exact=False
            ).first.wait_for()
        p.locator(".hero").scroll_into_view_if_needed()
        p.locator('[data-testid="stMain"]').evaluate("(el)=>el.scrollTop=0")
        p.wait_for_timeout(450)
        p.screenshot(path=str(root / f"{i + 1}.png"))
        print("Verified", title)
    p.locator('[data-testid="stSidebar"]').get_by_text(
        "Executive overview", exact=True
    ).click()
    p.get_by_text("Weekly orders").first.wait_for()
    p.set_viewport_size({"width": 390, "height": 844})
    p.wait_for_timeout(1200)
    assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    p.screenshot(path=str(root / "mobile.png"))
    browser.close()
