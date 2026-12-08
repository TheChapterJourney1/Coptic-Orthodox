#!/usr/bin/env python3
"""Browser smoke and responsive checks for the published static site."""
from __future__ import annotations

import json
import os
import sys
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000/")
VIEWPORTS = [
    ("mobile", 390, 844),
    ("tablet", 820, 1180),
    ("desktop", 1440, 900),
]


def main() -> int:
    failures: list[str] = []
    results: list[dict[str, object]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for label, width, height in VIEWPORTS:
            context = browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
                reduced_motion="reduce",
            )
            page = context.new_page()
            page_errors: list[str] = []
            bad_local_responses: list[str] = []
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on(
                "response",
                lambda response: bad_local_responses.append(
                    f"{response.status} {response.url}"
                )
                if response.status >= 400 and "127.0.0.1" in response.url
                else None,
            )
            # Third-party analytics and web fonts are not required for functional QA.
            page.route(
                re.compile(r"^https://(www\.googletagmanager\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)/"),
                lambda route: route.abort(),
            )
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)
            page.locator("#homeView").wait_for(state="visible", timeout=30000)
            page.locator("#tiles").wait_for(state="visible", timeout=30000)
            page.wait_for_timeout(500)

            layout = page.evaluate(
                """() => ({
                    viewport: innerWidth,
                    document: document.documentElement.scrollWidth,
                    body: document.body.scrollWidth,
                    title: document.title,
                    homeVisible: !document.querySelector('#homeView').hidden
                })"""
            )
            if layout["document"] > width + 1:
                failures.append(
                    f"{label}: horizontal overflow ({layout['document']}px > {width}px)"
                )
            if not layout["homeVisible"]:
                failures.append(f"{label}: home view did not render")

            # Theme control must update its accessible pressed state.
            theme = page.locator("#th")
            before_theme = theme.get_attribute("aria-pressed")
            theme.click()
            after_theme = theme.get_attribute("aria-pressed")
            if before_theme == after_theme:
                failures.append(f"{label}: theme toggle did not change aria-pressed")

            # Language menu opens and changes the document language.
            page.locator("#lgb").click()
            page.locator("#lgm").locator('button[data-l="en"]').click()
            if page.locator("html").get_attribute("lang") != "en":
                failures.append(f"{label}: English language switch failed")
            page.locator("#lgb").click()
            page.locator("#lgm").locator('button[data-l="ar"]').click()
            if page.locator("html").get_attribute("lang") != "ar":
                failures.append(f"{label}: Arabic language restore failed")

            if page_errors:
                failures.extend(f"{label}: JavaScript exception: {e}" for e in page_errors)
            if bad_local_responses:
                failures.extend(f"{label}: failed local request: {e}" for e in bad_local_responses)

            results.append(
                {
                    "viewport": label,
                    "size": f"{width}x{height}",
                    "document_width": layout["document"],
                    "theme_toggle": before_theme != after_theme,
                    "language_switch": page.locator("html").get_attribute("lang") == "ar",
                    "javascript_exceptions": len(page_errors),
                    "failed_local_responses": len(bad_local_responses),
                }
            )
            context.close()
        browser.close()

    print(json.dumps({"results": results, "failures": failures}, ensure_ascii=False, indent=2))
    if failures:
        print(f"Browser QA FAILED: {len(failures)} issue(s).", file=sys.stderr)
        return 1
    print("Browser QA PASSED: mobile, tablet, and desktop smoke checks.")
    return 0


if __name__ == "__main__":
    import re
    raise SystemExit(main())
