"""Verify communication failure controls and decision explanations in live Vision."""
import argparse

from playwright.sync_api import expect, sync_playwright


def verify(port: int) -> None:
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 940})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"http://127.0.0.1:{port}/")
        expect(page.locator("#phase")).to_have_text("Ready", timeout=15000)
        page.click("#chaos")
        page.click("[data-kind=loss]")
        page.locator(".controller").last.select_option("adaptive")
        expect(page.locator("#apply")).to_be_disabled()
        page.locator(".controller").last.select_option("marl")
        page.select_option("#loss", "100")
        page.select_option("#speed", "50")
        page.click("#run")
        expect(page.locator("#phase")).to_have_text("Running", timeout=20000)
        page.wait_for_timeout(3000)
        page.click("#run")
        step = page.locator("#step")
        expect(step).to_be_enabled()
        page.click("#apply")
        bar = page.locator("#activeEvents")
        for _ in range(2):
            step.click()
        expect(bar).to_contain_text("0/24 messages · 9 local fallback")
        page.locator(".map canvas").last.press("Enter")
        box = page.locator(".inspect").last
        expect(box).to_contain_text("Local fallback")
        expect(box.locator(".ranking span")).to_have_count(3)
        page.mouse.move(1, 1)
        page.screenshot(path="outputs/outage.png", full_page=True)
        page.click("#clear")
        for _ in range(2):
            step.click()
        expect(bar).to_contain_text("24/24 messages · 0 local fallback")
        expect(box).to_contain_text("Model choice")
        page.set_viewport_size({"width": 390, "height": 844})
        page.select_option("#loss", "50")
        page.click("#apply")
        for _ in range(2):
            step.click()
        expect(bar).to_contain_text("50% loss")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.click("#reset")
        expect(page.locator("#phase")).to_have_text("Ready", timeout=15000)
        assert not errors, errors
        browser.close()
        print("Passed blackout, per-agent explanation, restored communication and mobile loss controls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    verify(parser.parse_args().port)
