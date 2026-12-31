"""Exercise both projections, the Berkeley preset and large maps on desktop and mobile."""
import argparse

from playwright.sync_api import expect, sync_playwright


def verify(port: int) -> None:
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"http://127.0.0.1:{port}/")
        phase = page.locator("#phase")
        expect(phase).to_have_text("Ready", timeout=15000)
        page.select_option("#preset", "berkeley")
        page.wait_for_url("**/?network=berkeley")
        expect(phase).to_have_text("Ready", timeout=15000)
        expect(page.locator("#network")).to_contain_text("8 junctions")
        expect(page.locator(".credit").first).to_be_visible()
        page.select_option("#speed", "20")
        page.click("#run")
        expect(phase).to_have_text("Running", timeout=20000)
        page.wait_for_timeout(4200)
        page.click("#run")
        expect(page.locator("#step")).to_be_enabled()
        expect(page.locator("#preset")).to_be_disabled()
        expect(page.locator(".kpis b").first).not_to_have_text("0")
        page.locator(".carScale").first.click()
        expect(page.locator(".carScale span").last).to_have_text("1.5×")
        page.mouse.move(1, 1)
        page.screenshot(path="outputs/berkeley.png", full_page=True)
        page.keyboard.press("f")
        expect(page.locator("#theater")).to_have_attribute("aria-pressed", "true")
        height = page.locator(".map").first.bounding_box()["height"]
        assert height > 720
        page.locator(".projection").last.click()
        page.locator(".carScale").last.click()
        expect(page.locator(".carScale span").first).to_have_text("2×")
        page.locator(".expand").first.click()
        expect(page.locator("article").last).to_be_hidden()
        page.mouse.move(1, 1)
        page.screenshot(path="outputs/large9.png")
        page.keyboard.press("Escape")
        expect(page.locator("article").last).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        page.click("#theater")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Escape")
        page.click("#reset")
        expect(phase).to_have_text("Ready", timeout=15000)
        assert not errors, errors
        browser.close()
        print(f"Berkeley, large maps ({height}px), single-panel 2D, mobile and reset passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    verify(parser.parse_args().port)
