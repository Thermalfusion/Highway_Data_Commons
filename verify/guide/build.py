"""Turn guide.html into Check_the_Source.pdf, with accessibility tags and bookmarks.

Run: BROWSER_PATH="/path/to/a/Chromium/browser" uv run --no-project --with playwright python verify/guide/build.py
Leave BROWSER_PATH out if Playwright has its own Chromium installed.
"""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("BROWSER_PATH"))
    page = browser.new_page()
    page.goto((HERE / "guide.html").as_uri())
    page.pdf(
        path=HERE / "Check_the_Source.pdf",
        prefer_css_page_size=True,
        print_background=True,
        tagged=True,
        outline=True,
    )
    browser.close()
