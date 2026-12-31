"""Exercise the live paired intervention workflow in Chrome."""
import argparse
import json

from playwright.sync_api import expect, sync_playwright


def verify(port):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1380, "height": 890})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"http://127.0.0.1:{port}/")
        expect(page.locator("#phase")).to_have_text("Ready", timeout=15000)
        page.click("#chaos")
        page.select_option("#edge", "A1B1")
        page.click("#apply")
        log = page.locator("#log")
        expect(log).to_have_text("Event log (1)", timeout=20000)
        expect(page.locator(".rescue").last).to_contain_text("Request", timeout=15000)
        page.click("#run")
        expect(page.locator("#step")).to_be_enabled()
        page.mouse.move(1, 1)
        page.screenshot(path="outputs/corridor.png", full_page=True)
        page.click("[data-kind=closure]")
        page.select_option("#edge", "A1B1")
        page.click("#apply")
        expect(page.locator("#error")).to_contain_text("reserved")
        expect(log).to_have_text("Event log (1)")
        page.select_option("#edge", "B0B1")
        page.click("#apply")
        expect(log).to_have_text("Event log (2)")
        page.set_viewport_size({"width": 390, "height": 844})
        page.click("[data-kind=surge]")
        page.select_option("#edge", "A2B2")
        page.click("#apply")
        expect(log).to_have_text("Event log (3)")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.click("#clear")
        expect(log).to_have_text("Event log (4)")
        page.click("[data-kind=incident]")
        page.select_option("#edge", "B2C2")
        page.click("#apply")
        expect(log).to_have_text("Event log (5)")
        log.click()
        with page.expect_download() as download:
            page.click("#saveLog")
        data = json.loads(download.value.path().read_text())
        assert [e["kind"] for e in data["events"]] == [
            "ambulance", "closure", "surge", "clear", "incident"
        ]
        a, b = data["results"]
        assert a["time_s"] == b["time_s"]
        assert a["road"] == b["road"] and a["road"]["kind"] == "incident"
        page.keyboard.press("Escape")
        page.click("#reset")
        expect(page.locator("#phase")).to_have_text("Ready", timeout=15000)
        expect(log).to_be_disabled()
        assert not errors, errors
        browser.close()
        print("Passed desktop dispatch, rejection, mobile events, JSON export and reset")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    verify(parser.parse_args().port)
