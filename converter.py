"""HTML deck -> PDF converter.

Strategy:
  1. Open the HTML in headless Chromium via Playwright.
  2. Wait for the in-page "bundler" to finish unpacking assets and replacing the
     document. The original page boots with a `__bundler_loading` indicator; the
     real deck mounts a `<deck-stage>` element with `<section data-deck-slide>`
     children.
  3. Force every slide to lay out as its own page-sized block (the runtime
     normally stacks them on top of each other with `position:absolute` and
     reveals one at a time via `data-deck-active`).
  4. Print to a PDF whose page size matches the slide's native pixel dimensions
     so there's no scaling artifact.

This module exposes one public coroutine: `convert(html_path, pdf_path)`.
"""

from __future__ import annotations

import asyncio
import pathlib
from dataclasses import dataclass
from typing import Optional

from playwright.async_api import async_playwright, Page


# When the bundler finishes, the deck is one of these patterns. We probe in
# order; the first that yields a non-empty list wins.
SLIDE_SELECTORS = (
    "section[data-deck-slide]",
    "[data-deck-slide]",
    "deck-stage > section",
    "section.slide",
    ".reveal .slides > section",
    "[data-slide]",
)


@dataclass
class DeckInfo:
    selector: str
    count: int
    width: int
    height: int


# Injected after the bundler has unpacked. Lays every slide out as a full-page
# static block so the PDF engine paginates one slide per page.
PRINT_CSS = r"""
@page { margin: 0; }
html, body {
  margin: 0 !important;
  padding: 0 !important;
  background: transparent !important;
}
/* Disable any transform / positioning the deck runtime applies to the stage */
deck-stage, .deck-stage, [data-deck-stage] {
  position: static !important;
  display: block !important;
  width: __W__px !important;
  height: auto !important;
  transform: none !important;
  overflow: visible !important;
}
/* Each slide becomes its own page-sized static block. */
__SLIDE_SEL__ {
  position: static !important;
  display: block !important;
  width: __W__px !important;
  height: __H__px !important;
  margin: 0 !important;
  padding: 0 !important;
  transform: none !important;
  opacity: 1 !important;
  visibility: visible !important;
  page-break-after: always !important;
  break-after: page !important;
  overflow: hidden !important;
}
/* Last slide should not produce a trailing blank page. */
__SLIDE_SEL__:last-of-type {
  page-break-after: auto !important;
  break-after: auto !important;
}
/* Kill any "current slide only" reveal mechanism — show all. */
__SLIDE_SEL__:not([data-deck-active]) { display: block !important; }
/* Loading/thumbnail nodes left behind by the bundler */
#__bundler_loading, #__bundler_thumbnail, #__bundler_err { display: none !important; }
"""


DETECT_JS = r"""
(selectors) => {
  for (const sel of selectors) {
    const nodes = document.querySelectorAll(sel);
    if (nodes.length >= 1) {
      const first = nodes[0];
      const r = first.getBoundingClientRect();
      return {
        selector: sel,
        count: nodes.length,
        width: Math.round(r.width) || 1600,
        height: Math.round(r.height) || 900,
      };
    }
  }
  return null;
}
"""


async def _wait_for_deck(page: Page, timeout_ms: int = 45000) -> DeckInfo:
    # The bundler replaces document.documentElement after JS unpacks assets.
    # We can't rely on the original loading indicator surviving — wait instead
    # for some slide-shaped element to exist.
    deadline = asyncio.get_event_loop().time() + timeout_ms / 1000
    last_err: Optional[Exception] = None
    while asyncio.get_event_loop().time() < deadline:
        try:
            info = await page.evaluate(DETECT_JS, list(SLIDE_SELECTORS))
        except Exception as e:
            last_err = e
            info = None
        if info and info["count"] >= 1 and info["width"] >= 200:
            return DeckInfo(**info)
        await page.wait_for_timeout(250)
    raise TimeoutError(
        f"Could not detect any slides within {timeout_ms} ms. last_err={last_err}"
    )


async def _settle(page: Page) -> None:
    try:
        await page.wait_for_load_state("networkidle", timeout=10000)
    except Exception:
        pass
    # Allow late image decodes / font swaps to settle.
    await page.wait_for_timeout(800)
    # If document.fonts is available, wait for them.
    try:
        await page.evaluate(
            "() => document.fonts && document.fonts.ready ? document.fonts.ready : null"
        )
    except Exception:
        pass


async def convert(html_path: str | pathlib.Path, pdf_path: str | pathlib.Path) -> DeckInfo:
    html_path = pathlib.Path(html_path).resolve()
    pdf_path = pathlib.Path(pdf_path).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    file_url = html_path.as_uri()

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        # Initial viewport is just a hint; actual page size for PDF is set on
        # the .pdf() call below.
        ctx = await browser.new_context(viewport={"width": 1600, "height": 900})
        page = await ctx.new_page()

        await page.goto(file_url, wait_until="load", timeout=60000)
        info = await _wait_for_deck(page)
        await _settle(page)

        css = (
            PRINT_CSS
            .replace("__SLIDE_SEL__", info.selector)
            .replace("__W__", str(info.width))
            .replace("__H__", str(info.height))
        )
        await page.add_style_tag(content=css)
        # Give layout one more tick to apply the override.
        await page.wait_for_timeout(300)

        pdf_bytes = await page.pdf(
            path=str(pdf_path),
            width=f"{info.width}px",
            height=f"{info.height}px",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            prefer_css_page_size=False,
        )
        await browser.close()
        return info


def convert_sync(html_path, pdf_path) -> DeckInfo:
    return asyncio.run(convert(html_path, pdf_path))


if __name__ == "__main__":
    import sys, time
    src = pathlib.Path(sys.argv[1])
    dst = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".pdf")
    t0 = time.time()
    info = convert_sync(src, dst)
    dt = time.time() - t0
    print(f"OK: {dst} ({info.count} slides, {info.width}x{info.height}, {dt:.1f}s)")
