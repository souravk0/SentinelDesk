import os
from playwright.sync_api import sync_playwright, expect

url = "http://127.0.0.1:8000"
with sync_playwright() as p:
    browser = p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if "CHROME" in os.environ else {}))
    for width in (1280, 375):
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(url)
        summary_data = page.request.get(url + "/api/events/summary").json()
        expected = "No authorized counts"
        if summary_data["latest_report"]:
            expected = "hourly groups" if summary_data["buckets"] else "Only explicit zero"
            page.locator(".volume summary").click()
            expect(page.get_by_role("table", name="Reports by UTC hour")).to_be_visible()
        else:
            expect(page.locator(".volume")).to_have_count(0)
        expect(page.locator(".events")).to_contain_text(expected)
        rows = page.locator(".row")
        expect(rows).to_have_count(25)
        summary = page.locator("aside")
        expect(summary).to_contain_text("25 shown")
        expect(summary).to_contain_text("Official CISA KEV feed")
        trends = page.get_by_role("region", name="Monthly KEV additions")
        months = trends.locator("tbody tr")
        expect(months).to_have_count(6)
        latest = page.request.get(url + "/api/inbox").json()["trends"]
        expect(months.first.locator("th")).to_have_text(latest[0]["month"])
        expect(months.first.locator("td")).to_have_text([
            str(latest[0]["known"]), str(latest[0]["unknown"]),
            str(latest[0]["known"] + latest[0]["unknown"])])
        trends.get_by_role("button", name="Show all months").press("Enter")
        expect(months).to_have_count(len(latest))
        trends.get_by_role("button", name="Show latest six months").click()
        expect(months).to_have_count(6)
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
        search = page.get_by_role("searchbox", name="Vendor or product")
        search.fill("mICROsoft")
        search.press("Enter")
        expect(rows.first).to_contain_text("Microsoft")
        page.get_by_text("Next results").click()
        expect(page.get_by_text("Page 2 of", exact=False)).to_be_visible()
        page.get_by_role("button", name="Known", exact=True).click()
        expect(page.get_by_text("Page 1 of", exact=False)).to_be_visible()
        expect(page.locator(".row .Known")).to_have_count(25)
        expect(rows.first).to_contain_text("Microsoft")
        page.route("**/api/inbox?*", lambda route: route.abort(), times=1)
        search.fill("Windows")
        search.press("Enter")
        page.get_by_text("Retry", exact=False).click()
        expect(rows.first).to_contain_text("Windows")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        search.fill("no-such-product-987654")
        search.press("Enter")
        expect(page.get_by_text("No matching alerts", exact=False)).to_be_visible()
        expect(page.locator("article")).to_have_count(0)
        page.get_by_text("Clear search").click()
        expect(page.locator(".row .Known")).to_have_count(25)
        if summary_data["buckets"]:
            page.get_by_text("Review hourly groups").click()
            draft = page.locator(".events fieldset").first.locator("select")
            draft.select_option("Needs follow-up")
        search.fill("Microsoft")
        search.press("Enter")
        expect(rows.first).to_contain_text("Microsoft")
        page.get_by_text("Next results").click()
        expect(page.get_by_text("Page 2 of", exact=False)).to_be_visible()
        start = page.get_by_label("Start date")
        end = page.get_by_label("End date")
        start.fill("2023-01-01")
        expect(page.get_by_text("Page 1 of", exact=False)).to_be_visible()
        end.fill("2026-01-01")
        filtered = page.request.get(
            url + "/api/inbox?q=Microsoft&status=Known&start=2023-01-01&end=2026-01-01"
        ).json()
        expected_dates = [row["observed"] for row in filtered["advisories"]]
        expect(page.locator(".row .Known")).to_have_count(len(expected_dates))
        expect(rows.locator("time")).to_have_text(expected_dates)
        expect(trends.locator(".trend-total")).to_contain_text(
            f'{filtered["matches"]} known · 0 unknown')
        day = rows.first.locator("time").inner_text()
        end.fill("2022-12-31")
        expect(page.locator("#date-error")).to_be_visible()
        expect(rows).to_have_count(0)
        start.fill(day)
        page.route("**/api/inbox?*", lambda route: route.abort(), times=1)
        end.fill(day)
        page.get_by_text("Retry", exact=False).click()
        expect(rows.first.locator("time")).to_have_text(day)
        expect(months).to_have_count(1)
        assert set(rows.locator("time").all_inner_texts()) == {day}
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        start.fill("2099-01-01")
        end.fill("2099-01-01")
        expect(page.get_by_text("No matching alerts", exact=False)).to_be_visible()
        expect(trends).to_contain_text("No overlap")
        page.get_by_text("Clear dates").click()
        expect(page.locator(".row .Known")).to_have_count(25)
        expect(search).to_have_value("Microsoft")
        if summary_data["buckets"]:
            expect(draft).to_have_value("Needs follow-up")
        print(width, "passed")
    browser.close()
