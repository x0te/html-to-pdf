"""Generate the screenshot used in README.md."""
import asyncio, pathlib
from playwright.async_api import async_playwright

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "screenshot.png"

async def main():
    OUT.parent.mkdir(exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 900, "height": 720}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.goto("http://127.0.0.1:8765/", wait_until="networkidle")
        await page.wait_for_timeout(300)
        # Populate the queue with a representative state (queued + working + done)
        await page.evaluate("""
          const fi = document.getElementById('file');
          const dt = new DataTransfer();
          const f1 = new File(['<html></html>'], 'paper_review_LTX.html', { type: 'text/html' });
          const f2 = new File(['<html></html>'], 'paper_review_SAM_AUDIO.html', { type: 'text/html' });
          const f3 = new File(['<html></html>'], 'paper_review_SALVA.html', { type: 'text/html' });
          Object.defineProperty(f1, 'size', { value: 12_740_855 });
          Object.defineProperty(f2, 'size', { value: 11_694_280 });
          Object.defineProperty(f3, 'size', { value: 17_313_914 });
          dt.items.add(f1); dt.items.add(f2); dt.items.add(f3);
          fi.files = dt.files;
          fi.dispatchEvent(new Event('change', { bubbles: true }));
        """)
        # Fake the visual state of the queue rows.
        await page.evaluate("""
          const rows = document.querySelectorAll('.row');
          if (rows.length >= 3) {
            rows[0].className = 'row done';
            rows[0].querySelector('.meta').textContent = '12.2 MB · 슬라이드 27장 · 5.3초';
            rows[0].querySelector('.actions').innerHTML =
              '<a class="a-btn" href="#"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/></svg>PDF</a>';
            rows[1].className = 'row working';
            rows[1].querySelector('.meta').textContent = '11.2 MB · 변환 중...';
            rows[1].querySelector('.actions').innerHTML = '<span class="spin" style="color:var(--accent)"></span>';
            rows[2].className = 'row queued';
            rows[2].querySelector('.meta').textContent = '16.5 MB';
          }
          document.getElementById('go').disabled = true;
          document.getElementById('clear').disabled = true;
          document.getElementById('downloadAll').disabled = false;
        """)
        await page.wait_for_timeout(150)
        # Tight crop on the card
        card = await page.locator('.card').bounding_box()
        await page.screenshot(
            path=str(OUT),
            clip={"x": card["x"] - 24, "y": card["y"] - 24, "width": card["width"] + 48, "height": card["height"] + 48},
        )
        await browser.close()
        print(f"OK: {OUT}")

if __name__ == "__main__":
    asyncio.run(main())
