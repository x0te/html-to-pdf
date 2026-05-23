"""Screenshot the running UI for visual self-check."""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright

OUT = pathlib.Path(__file__).resolve().parent.parent / "tools" / "ui_screenshot.png"

async def main(url="http://127.0.0.1:8765/"):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1100, "height": 900}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.goto(url, wait_until="networkidle")
        await page.wait_for_timeout(300)
        await page.screenshot(path=str(OUT), full_page=False)
        # Also a "with files" state
        await page.evaluate("""
            const dt = new DataTransfer();
            const f1 = new File(['<html></html>'], 'sample_one.html', { type: 'text/html' });
            const f2 = new File(['<html></html>'], '260507_논문리뷰_02_SAM AUDIO.html', { type: 'text/html' });
            Object.defineProperty(f1, 'size', { value: 12740855 });
            Object.defineProperty(f2, 'size', { value: 11694280 });
            const fi = document.getElementById('file');
            const list = new DataTransfer();
            list.items.add(f1); list.items.add(f2);
            fi.files = list.files;
            fi.dispatchEvent(new Event('change', { bubbles: true }));
        """)
        await page.wait_for_timeout(200)
        await page.screenshot(path=str(OUT.parent / "ui_screenshot_with_files.png"), full_page=False)
        await browser.close()
        print(f"OK: {OUT}")

if __name__ == "__main__":
    asyncio.run(main())
