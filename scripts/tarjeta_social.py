"""Render styles/design/tarjeta-social.html to styles/social-card.png.

Needs Playwright with Chromium (`pip install playwright && playwright
install chromium`). Run from the repository root:

    uv run python scripts/tarjeta_social.py
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "styles" / "design" / "tarjeta-social.html"
TARGET = ROOT / "styles" / "social-card.png"


async def main() -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1200, "height": 630},
                                      device_scale_factor=1)
        await page.goto(SOURCE.as_uri())
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(TARGET))
        await browser.close()
    print(f"written {TARGET}")


if __name__ == "__main__":
    asyncio.run(main())
