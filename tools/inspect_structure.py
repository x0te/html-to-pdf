"""Open an example HTML in Playwright, wait for the bundler to render,
then dump structural info: viewport-size candidates, slide-container candidates,
and a list of likely slide elements."""

import sys, json, asyncio, pathlib
from playwright.async_api import async_playwright

HERE = pathlib.Path(__file__).resolve().parent.parent

INSPECT_JS = r"""
() => {
  // Find elements whose computed style suggests they are slides:
  // sized roughly like a viewport, positioned absolute/fixed/relative.
  const all = Array.from(document.querySelectorAll('body *'));
  const win = { w: window.innerWidth, h: window.innerHeight };
  const candidates = [];
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width < 400 || r.height < 300) continue;
    // Roughly slide-sized (≥ 60% of viewport in both dims)
    if (r.width < win.w * 0.6 || r.height < win.h * 0.6) continue;
    const cs = getComputedStyle(el);
    candidates.push({
      tag: el.tagName,
      id: el.id || null,
      cls: el.className && el.className.toString ? el.className.toString().slice(0, 120) : null,
      w: Math.round(r.width),
      h: Math.round(r.height),
      pos: cs.position,
      display: cs.display,
      childCount: el.children.length,
      dataAttrs: Object.fromEntries(
        Array.from(el.attributes || [])
          .filter(a => a.name.startsWith('data-'))
          .map(a => [a.name, a.value.slice(0, 60)])
      ),
    });
  }
  // Also collect: top-level body children
  const bodyKids = Array.from(document.body.children).map(el => ({
    tag: el.tagName,
    id: el.id || null,
    cls: (el.className && el.className.toString) ? el.className.toString().slice(0, 120) : null,
    childCount: el.children.length,
  }));
  // Look for common slide selectors
  const probes = [
    '.slide', '.reveal .slides section', 'section.slide', '[data-slide]',
    '.page', '.slide-page', '[class*="Slide"]', '[class*="slide"]',
    '.swiper-slide', '.deck-slide', 'main > section',
  ];
  const probeHits = {};
  for (const sel of probes) {
    try { probeHits[sel] = document.querySelectorAll(sel).length; } catch {}
  }
  return {
    title: document.title,
    viewport: win,
    bodyKids,
    candidates: candidates.slice(0, 20),
    probeHits,
    docHeight: document.documentElement.scrollHeight,
    bodyHeight: document.body.scrollHeight,
  };
}
"""

async def main(path: str):
    file_url = pathlib.Path(path).resolve().as_uri()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1600, "height": 900})
        page = await ctx.new_page()
        page.on("console", lambda m: print(f"[console.{m.type}] {m.text}", file=sys.stderr))
        print(f"[load] {file_url}", file=sys.stderr)
        await page.goto(file_url, wait_until="load")
        # Bundler shows "Unpacking..." then replaces document. Wait until the
        # __bundler_loading node is gone OR the body has substantive children.
        try:
            await page.wait_for_function(
                "() => !document.getElementById('__bundler_loading') "
                "|| document.body.children.length > 3",
                timeout=30000,
            )
        except Exception as e:
            print(f"[warn] wait_for_function: {e}", file=sys.stderr)
        # Settle: wait for network idle and a small extra delay for late layout
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        await page.wait_for_timeout(1500)
        info = await page.evaluate(INSPECT_JS)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        await browser.close()

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else str(
        HERE / "examples" / "260507_논문리뷰_01_LTX.html"
    )
    asyncio.run(main(target))
