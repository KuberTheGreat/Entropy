"""Run an end-to-end comparison in local Chrome against the live Vision service."""
import argparse
import csv
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def verify(port: int, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1360, "height": 820})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"http://127.0.0.1:{port}/")
        phase = page.locator("#phase")
        expect(phase).to_have_text("Ready", timeout=15000)
        assert page.locator("#reset").bounding_box()["y"] < 775
        page.locator("#help").click()
        page.keyboard.press("Escape")
        page.locator(".plus").first.click()
        page.locator(".fit").last.click()
        page.locator(".projection").first.click()
        expect(page.locator(".projection span").last).to_have_text("2D")
        page.locator(".projection").last.click()
        page.locator(".expand").first.click()
        expect(page.locator("article").last).to_be_hidden()
        page.locator(".expand").first.click()
        page.locator("#speed").select_option("50")
        page.locator("#step").click()
        expect(phase).to_have_text("Paused", timeout=20000)
        expect(page.locator("#step")).to_be_enabled()
        page.locator("#run").click()
        expect(phase).to_have_text("Running")
        expect(page.locator(".kpis b").first).not_to_have_text("0", timeout=5000)
        page.locator("#run").click()
        expect(phase).to_have_text("Paused")
        expect(page.locator("#step")).to_be_enabled()
        page.locator(".map canvas").first.press("Enter")
        expect(page.locator(".inspect").last).to_be_visible()
        page.locator(".inspect button").first.click()
        page.locator("#run").click()
        expect(phase).to_have_text("Completed", timeout=120000)
        page.mouse.move(1, 1)
        page.screenshot(path=folder/"comparison.png", full_page=True)
        page.locator("#stats").click()
        page.locator("#metric").select_option("waiting_vehicle_s")
        expect(page.locator("tbody tr")).to_have_count(7)
        page.screenshot(path=folder/"analytics.png", full_page=True)
        with page.expect_download() as download:
            page.locator("#export").click()
        csv_path = folder/"comparison.csv"
        download.value.save_as(csv_path)
        rows = list(csv.DictReader(csv_path.open()))
        assert rows and len(rows) % 2 == 0
        for a, b in zip(rows[::2], rows[1::2]):
            assert (a["side"], b["side"]) == ("A", "B")
            assert all(a[key] == b[key] for key in ("time_s", "seed", "scenario"))
        print(len(rows), "CSV rows", rows[-2]["controller"], rows[-1]["controller"],
              "last simulation time", rows[-1]["time_s"])
        page.locator("#reset").click()
        expect(phase).to_have_text("Ready")
        page.locator("#sim").click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#scenario").select_option("rush-hour")
        page.locator("#seed").fill("89")
        page.locator(".controller").first.select_option("adaptive")
        if page.locator('option[value="dqn"]').first.is_enabled():
            page.locator(".controller").last.select_option("dqn")
        page.locator("#step").click()
        expect(phase).to_have_text("Paused", timeout=20000)
        expect(page.locator("#step")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=folder/"mobile.png", full_page=True)
        page.locator("#reset").click()
        expect(phase).to_have_text("Ready", timeout=15000)
        assert not errors, errors
        print("Controls, inspection, analytics, export, mobile layout and reset passed")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=Path("outputs/vision"))
    args = parser.parse_args()
    verify(args.port, args.output)
