"""Verify both versions of the case study without any external requests."""
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def verify() -> None:
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        for path, width in (("portfolio/index.html", 1440), ("dist/entropy.html", 390)):
            page = browser.new_page(viewport={"width": width, "height": 920}, offline=True)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(Path(path).resolve().as_uri())
            expect(page.locator("#delta")).to_have_text("−42.0%")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=f"outputs/portfolio-{width}.png", full_page=True)
            for button in page.locator("#gallery button").all():
                button.click()
                page.locator("#scene").evaluate("img => img.decode()")
            for button in page.locator("#demand button").all():
                button.click()
                for index in range(4):
                    page.select_option("#metric", index=index)
                    expect(page.locator(".row")).to_have_count(4)
                    assert all(float(v.replace(",", "")) > 0 for v in page.locator(".row b").all_text_contents())
            assert not errors, errors
            page.close()
            print("Offline case study passed", path, width)
        browser.close()


if __name__ == "__main__":
    verify()
