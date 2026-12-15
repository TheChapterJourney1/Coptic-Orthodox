#!/usr/bin/env python3
"""Browser smoke and responsive checks for the published static site."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000/")
VIEWPORTS = [
    ("mobile", 390, 844),
    ("tablet", 820, 1180),
    ("desktop", 1440, 900),
]


def check_generated_synaxarium_sources(failures: list[str]) -> None:
    """Check exact St-Takla source links in generated day pages."""
    months = [
        ("tout", "01-Toot"), ("baba", "02-Babah"), ("hator", "03-Hatoor"),
        ("kiahk", "04-Keyahk"), ("toba", "05-Topah"), ("amshir", "06-Amsheer"),
        ("baramhat", "07-Baramhat"), ("baramouda", "08-Bermodah"),
        ("bashans", "09-Bashans"), ("baouna", "10-Bawoonah"),
        ("abib", "11-Abeeb"), ("mesra", "12-Mesraa"), ("nasie", "13-Nasea"),
    ]
    for month_index, (slug, source_folder) in enumerate(months, start=1):
        data_path = Path("data") / "synaxarium" / f"{month_index:02d}.json"
        if not data_path.is_file():
            failures.append(f"Synaxarium: missing month data {data_path}")
            continue
        data = json.loads(data_path.read_text(encoding="utf-8"))
        for day in data.get("days", []):
            if not any(not entry.get("hidden") for entry in day.get("entries", [])):
                continue
            page_path = Path("synaxarium") / slug / str(day["day"]) / "index.html"
            if not page_path.is_file():
                failures.append(f"Synaxarium: missing generated day page {page_path}")
                continue
            expected = (
                "https://st-takla.org/Full-Free-Coptic-Books/Synaxarium-or-Synaxarion/"
                f"{source_folder}/{day['day']:02d}-{source_folder[3:]}.html"
            )
            if f'href="{expected}"' not in page_path.read_text(encoding="utf-8"):
                failures.append(f"Synaxarium: incorrect source link for {month_index}/{day['day']}: {expected}")


def main() -> int:
    failures: list[str] = []
    if os.environ.get("CHECK_PRIVACY_PAGE") == "1":
        check_generated_synaxarium_sources(failures)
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

        # Exercise core journeys once in a clean mobile-sized browser context.
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            reduced_motion="reduce",
        )
        page = context.new_page()
        interaction_errors: list[str] = []
        page.on("pageerror", lambda exc: interaction_errors.append(str(exc)))
        page.route(
            re.compile(r"^https://(www\.googletagmanager\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)/"),
            lambda route: route.abort(),
        )
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)
        page.locator("#homeView").wait_for(state="visible", timeout=30000)

        if os.environ.get("EXPECT_LAZY_CAPSULES") == "1" and page.evaluate("CAPSULES.length") != 0:
            failures.append("capsules: content was loaded before the first user interaction")

        if os.environ.get("CHECK_PRIVACY_PAGE") == "1":
            # Daily-saints cards must include a saint whose Synaxarium entry is typed as an event.
            month_select = page.locator("#daily-saints-month")
            day_select = page.locator("#daily-saints-day")
            month_select.select_option("4")
            page.wait_for_function("document.querySelector('#daily-saints').getAttribute('aria-busy') === 'false'")
            day_select.select_option("12")
            michael_card = page.locator(".saint-day-card").filter(has_text="رئيس الملائكة الجليل ميخائيل")
            michael_card.wait_for(state="visible", timeout=15000)
            if michael_card.locator("h3").inner_text().strip() != "رئيس الملائكة الجليل ميخائيل":
                failures.append("daily saints: commemoration prefix was not removed from the saint name")
            if michael_card.locator("button").inner_text().strip() != "اعرف أكتر":
                failures.append("daily saints: card action label is incorrect")
            michael_card.locator("button").click()
            page.locator("#daily-saint-reading").wait_for(state="visible", timeout=10000)
            source_href = page.locator("#daily-saint-reading-source-link").get_attribute("href") or ""
            if not source_href.endswith("/04-Keyahk/12-Keyahk.html"):
                failures.append(f"daily saints: wrong Synaxarium source link for 12 Kiahk: {source_href}")
            if "التذكار الشهري لرئيس الملائكة الجليل ميخائيل" not in page.locator("#daily-saint-reading-title").inner_text():
                failures.append("daily saints: detail view did not show the original Synaxarium entry title")
            page.locator(".daily-saint-reading-close").click()
            page.locator("#daily-saint-reading").wait_for(state="hidden", timeout=10000)

            # Verify the canonical St-Takla folder and filename for all 13 Coptic months.
            st_takla_months = [
                "01-Toot", "02-Babah", "03-Hatoor", "04-Keyahk", "05-Topah",
                "06-Amsheer", "07-Baramhat", "08-Bermodah", "09-Bashans",
                "10-Bawoonah", "11-Abeeb", "12-Mesraa", "13-Nasea",
            ]
            for month_number, month_slug in enumerate(st_takla_months, start=1):
                month_select.select_option(str(month_number))
                page.wait_for_function("document.querySelector('#daily-saints').getAttribute('aria-busy') === 'false'")
                day_select.select_option("1")
                page.wait_for_function("document.querySelector('#daily-saints').getAttribute('aria-busy') === 'false'")
                first_card = page.locator(".saint-day-card").first
                first_card.wait_for(state="visible", timeout=15000)
                first_card.locator("button").click()
                page.locator("#daily-saint-reading").wait_for(state="visible", timeout=10000)
                actual_source = page.locator("#daily-saint-reading-source-link").get_attribute("href") or ""
                expected_source = f"/{month_slug}/01-{month_slug[3:]}.html"
                if not actual_source.endswith(expected_source):
                    failures.append(
                        f"daily saints: wrong St-Takla source for Coptic month {month_number}: {actual_source}"
                    )
                page.locator(".daily-saint-reading-close").click()
                page.locator("#daily-saint-reading").wait_for(state="hidden", timeout=10000)

        if os.environ.get("CHECK_PRIVACY_PAGE") == "1":
            if page.locator('a[href="/Coptic-Orthodox/privacy/"]').count() == 0:
                failures.append("privacy: homepage does not link to the privacy policy")
            privacy_page = context.new_page()
            privacy_page.route(
                re.compile(r"^https://(www\.googletagmanager\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)/"),
                lambda route: route.abort(),
            )
            privacy_page.goto(BASE_URL.rstrip("/") + "/privacy/", wait_until="domcontentloaded", timeout=60000)
            privacy_page.locator("#seo-ssr h1").wait_for(state="visible", timeout=10000)
            if privacy_page.locator("#seo-ssr h1").inner_text().strip() != "سياسة الخصوصية":
                failures.append("privacy: policy heading is missing or incorrect")
            if privacy_page.locator("#seo-ssr").is_hidden():
                failures.append("privacy: server-rendered policy content was hidden after hydration")
            if privacy_page.locator("#homeView").is_visible():
                failures.append("privacy: homepage content is visible instead of the policy page")
            policy_text = privacy_page.locator("#seo-ssr").inner_text()
            for required in ("Google Tag Manager", "localStorage", "الروابط الخارجية"):
                if required not in policy_text:
                    failures.append(f"privacy: policy is missing required disclosure: {required}")
            privacy_page.close()

        # Search indexes are built only when search is first used.
        check_deferred_search = os.environ.get("CHECK_PRIVACY_PAGE") == "1"
        if check_deferred_search and page.evaluate("'a1' in CAPSULES[0] || 'a2' in CAPSULES[0]"):
            failures.append("search: capsule index was eagerly built during initial page load")

        # Search results render without breaking the home shell.
        page.locator("#q").fill("يسوع")
        page.wait_for_function("capsulesReady === true", timeout=30000)
        page.wait_for_timeout(350)
        if page.locator("#secView").is_hidden():
            failures.append("search: results view did not open")
        if check_deferred_search and not page.evaluate("'a1' in CAPSULES[0] && 'a2' in CAPSULES[0]"):
            failures.append("search: deferred capsule index was not prepared on first search")
        page.locator("#q").fill("")

        # A capsule can be opened, favorited, and closed.
        capsule_section = page.evaluate("CAPSULES.find(c => c.t && c.h && SEC[c.c]).c")
        page.evaluate("(section) => { location.hash = section; }", capsule_section)
        page.locator("#secView").wait_for(state="visible", timeout=10000)
        page.locator("#secView .card").first.wait_for(state="visible", timeout=10000)
        if page.locator("#secView .card").count():
            selected_card = page.locator("#secView .card").first
            page.evaluate("""() => {
                window.__lastCardClick = null;
                document.addEventListener("click", event => {
                    window.__lastCardClick = {
                        target: event.target?.tagName || "",
                        targetClass: event.target?.className || "",
                        cardText: event.target?.closest(".card")?.innerText || ""
                    };
                }, true);
            }""")
            selected_card.click()
            try:
                page.locator("#reader").wait_for(state="visible", timeout=10000)
            except Exception as exc:
                debug = page.evaluate("""() => ({
                    hash: location.hash,
                    capsuleCount: CAPSULES.length,
                    capsulesReady: capsulesReady,
                    sectionVisible: !document.querySelector('#secView').hidden,
                    readerHidden: document.querySelector('#reader').hidden,
                    cardCount: document.querySelectorAll('#secView .card').length,
                    cardText: document.querySelector('#secView .card')?.innerText || '',
                    cardHtml: document.querySelector('#secView .card')?.outerHTML.slice(0, 1200) || '',
                    cardDisabled: document.querySelector('#secView .card')?.disabled ?? null,
                    cardRect: (() => { const r = document.querySelector('#secView .card')?.getBoundingClientRect(); return r ? {x:r.x,y:r.y,width:r.width,height:r.height} : null; })(),
                    hitTarget: (() => { const e=document.querySelector('#secView .card'); if(!e)return null; const r=e.getBoundingClientRect(); const h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2); return h ? {tag:h.tagName,className:h.className} : null; })(),
                    lastCardClick: window.__lastCardClick,
                    inertAncestors: (() => { const e=document.querySelector('#secView .card'); const a=[]; for(let n=e;n;n=n.parentElement){if(n.inert||n.hasAttribute('inert'))a.push({tag:n.tagName,id:n.id,className:n.className});} return a; })(),
                    cardPointerEvents: getComputedStyle(document.querySelector('#secView .card')).pointerEvents,
                    cardVisibility: getComputedStyle(document.querySelector('#secView .card')).visibility,
                    activeElement: document.activeElement?.outerHTML?.slice(0, 300) || '',
                    scriptErrors: window.__qaErrors || []
                })""")
                failures.append("capsule reader: card click did not open reader; " + json.dumps({"error": str(exc), "debug": debug, "page_errors": interaction_errors}, ensure_ascii=False))
                debug = None
            if page.locator("#reader").is_visible():
                page.locator("#rfav").click()
                if page.locator("#rfav").get_attribute("aria-pressed") != "true":
                    failures.append("favorites: favorite button did not toggle")
                page.locator("#rx").click()
                page.locator("#reader").wait_for(state="hidden", timeout=10000)
        else:
            failures.append("capsules: no capsule cards rendered in the first populated section")

        # Journal data can be saved locally and appears in the entry list.
        page.evaluate("location.hash = 'journal'")
        page.locator(".jta").wait_for(state="visible", timeout=10000)
        page.locator(".jta").fill("اختبار المتصفح الآلي")
        page.locator(".jsv").click()
        journal_ok = True
        try:
            page.locator(".jitem").filter(has_text="اختبار المتصفح الآلي").wait_for(state="visible", timeout=10000)
        except Exception as exc:
            journal_ok = False
            debug = page.evaluate("""() => ({
                hash: location.hash,
                status: document.querySelector('.jst')?.textContent || '',
                textarea: document.querySelector('.jta')?.value || '',
                saved: localStorage.getItem('kr_journal'),
                items: document.querySelectorAll('.jitem').length,
                listText: document.querySelector('.jlist')?.innerText || '',
                visibleText: document.body.innerText.slice(-1200)
            })""")
            failures.append(
                "journal save: entry did not appear; "
                + json.dumps({"error": str(exc), "debug": debug, "page_errors": interaction_errors}, ensure_ascii=False)
            )

        # User-authored journal text must remain text, never become executable markup.
        if journal_ok:
            payload = '<svg onload="window.__journalXss=1"></svg>'
            page.evaluate("window.__journalXss = 0")
            page.locator(".jta").fill(payload)
            page.locator(".jsv").click()
            entry = page.locator(".jitem").filter(has_text=payload).first
            entry.wait_for(state="visible", timeout=10000)
            journal_text = entry.locator(".jtx")
            if journal_text.evaluate("(el) => el.querySelector('svg') !== null"):
                failures.append("journal security: user text was interpreted as SVG markup")
            if page.evaluate("window.__journalXss") != 0:
                failures.append("journal security: user-authored event handler executed")
            if journal_text.evaluate("(el) => el.textContent") != payload:
                failures.append("journal security: saved text did not round-trip literally")

        # The quiz starts and accepts an answer.
        page.evaluate("location.hash = 'game'")
        page.locator("#gw .btn.solid").wait_for(state="visible", timeout=10000)
        page.locator("#gw .btn.solid").click()
        page.locator(".gopt button").first.wait_for(state="visible", timeout=10000)
        page.wait_for_timeout(500)  # quiz briefly locks answers after rendering
        page.locator(".gopt button").first.click()
        page.locator(".gx").wait_for(state="visible", timeout=10000)

        # Bible navigation loads the book index, chapter list, and verse records.
        page.evaluate("location.hash = 'holy-bible'")
        page.locator(".krm .opts button").first.wait_for(state="visible", timeout=10000)
        page.locator(".krm .opts button").first.click()
        page.locator(".kr-bk").first.wait_for(state="visible", timeout=15000)
        page.locator(".kr-bk").first.click()
        page.locator(".kr-cn").first.wait_for(state="visible", timeout=10000)
        page.locator(".kr-cn").first.click()
        page.locator(".kr-v").first.wait_for(state="visible", timeout=15000)
        page.locator(".kr-v").first.click()
        page.locator(".kr-hl").wait_for(state="visible", timeout=10000)
        page.locator(".kr-sw").first.click()
        if page.locator(".kr-sw").first.get_attribute("aria-pressed") != "true":
            failures.append("Bible reader: verse highlight control did not activate")
        page.keyboard.press("Escape")

        # Character-identification game and church calendar archive render.
        page.evaluate("location.hash = 'who'")
        page.locator("#gw .btn.solid").wait_for(state="visible", timeout=10000)
        page.locator("#gw .btn.solid").click()
        page.locator(".wans button").first.wait_for(state="visible", timeout=10000)
        page.locator(".wans button").first.click()
        page.wait_for_timeout(300)
        if not page.locator("#gw").is_visible():
            failures.append("who-am-I game: question screen disappeared after an answer")
        page.evaluate("location.hash = 'arch'")
        page.locator("#arBox").wait_for(state="visible", timeout=10000)
        # Opening the archive intentionally presents an occasion-type dialog.
        # Close that modal before testing the separate daily-message dialog.
        page.locator("#apk.on .x").wait_for(state="visible", timeout=5000)
        page.locator("#apk.on .x").click()

        # Daily verse prompt opens and closes.
        page.evaluate("location.hash = ''")
        page.locator("#mqb").click()
        page.locator("#mq").wait_for(state="visible", timeout=10000)
        page.locator("#mqx").click()
        page.locator("#mq").wait_for(state="hidden", timeout=10000)

        if interaction_errors:
            failures.extend(f"interaction journey: JavaScript exception: {e}" for e in interaction_errors)
        results.append(
            {
                "interaction_journeys": [
                    "search",
                    "capsule and favorites",
                    "journal save",
                    "quiz answer",
                    "Bible book/chapter/verse/highlight",
                ],
                "javascript_exceptions": len(interaction_errors),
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
