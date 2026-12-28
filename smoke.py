import os
from playwright.sync_api import sync_playwright, expect

url = "http://127.0.0.1:8000"
with sync_playwright() as p:
    browser = p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if "CHROME" in os.environ else {}))
    for width in (1280, 375):
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(url)
        summary_data = page.request.get(url + "/api/events/summary").json()
        expected = "hourly groups" if summary_data["buckets"] else "No authorized counts"
        expect(page.locator(".events")).to_contain_text(expected)
        rows = page.locator(".row")
        expect(rows).to_have_count(25)
        summary = page.locator("aside")
        expect(summary).to_contain_text("25 shown")
        expect(summary).to_contain_text("Official CISA KEV feed")
        rows.nth(1).click()
        expect(page.locator("article")).to_contain_text(rows.nth(1).locator("b").inner_text())
        for level, count in [("Known", 25), ("Unknown", 25)]:
            page.get_by_role("button", name=level, exact=True).click()
            expect(page.locator(".row ." + level)).to_have_count(count)
            expect(rows).to_have_count(count)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.route("**/api/inbox", lambda route: route.abort(), times=1)
        page.get_by_text("All", exact=True).click()
        page.get_by_text("Retry", exact=False).click()
        expect(rows).to_have_count(25)
        assert page.request.get(url + "/api/alerts?status=invalid").status == 422
        print(width, "passed")
    browser.close()
