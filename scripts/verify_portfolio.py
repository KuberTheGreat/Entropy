"""Exercise the interactive report and assert that playback never opens a connection."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def replay(page, mobile: bool) -> None:
    def activate(item):
        item.tap() if mobile else item.click()

    activate(page.locator(".try"))
    play = page.locator("#play")
    expect(play).to_be_enabled(timeout=12000)
    page.select_option("#rate", "12")
    activate(play)
    expect(page.locator("#time")).not_to_have_text("02:01")
    activate(play)
    expect(play).to_have_text("Play")
    activate(page.locator(".projection").first)
    expect(page.locator(".projection span").last).to_have_text("2D")
    activate(page.locator(".carScale").last)
    expect(page.locator(".carScale span").first).to_have_text("1.5×")
    activate(page.locator(".plus").first)
    activate(page.locator(".fit").last)
    page.locator("#twins canvas").first.press("Enter")
    expect(page.locator("#readout")).to_contain_text("Junction")
    page.locator("#seek").press("End")
    expect(play).to_have_text("Replay")
    choices = page.locator(".policy select")
    for key, arrived, wait in (("marl",141,"8,046"), ("dqn",141,"10,137"),
                               ("adaptive",148,"7,147"), ("fixed_time",119,"16,698")):
        choices.first.select_option(key)
        assert choices.last.input_value() != key
        expect(page.locator(".totals").first).to_contain_text(f"Arrived {arrived}Wait {wait} s")
    activate(page.locator("#restart"))
    expect(page.locator("#time")).to_have_text("00:00")


def verify(url: str | None) -> None:
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        cases = [(url, w) for w in (1440, 390, 360)] if url else [
            ("portfolio/index.html", 1440), ("dist/entropy.html", 390)]
        for path, width in cases:
            page = browser.new_page(viewport={"width": width, "height": 920}, offline=not url,
                                    has_touch=width<600, is_mobile=width<600)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            requests = []
            page.on("websocket", lambda socket: errors.append(socket.url))
            page.on("request", lambda req: requests.append(req.url))
            response = page.goto(url or Path(path).resolve().as_uri(), timeout=30000)
            if url:
                assert response.ok and response.body() == Path("dist/entropy.html").read_bytes()
            replay(page, width < 600)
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
            if url:
                assert requests == [url], requests
            page.close()
            print("Case study and replay passed", path, width)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    verify(parser.parse_args().url)
