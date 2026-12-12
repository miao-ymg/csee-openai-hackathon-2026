"""Replay the human and assistant paths through the local ERP."""
from copy import deepcopy
import re

from playwright.async_api import expect

STATEMENTS = "/finance/reconciliation"
SAMPLE_EMAIL = "November 2026 Commission Statement"
SAMPLE_RECORD = "LM-2026-11-184"


def navigation(page):
    return page.get_by_role("navigation", name="Main navigation")


async def email(page, subject):
    await page.get_by_role("region", name="Shared inbox").get_by_role("link", name=re.compile(re.escape(subject))).click()
    await expect(page.get_by_role("heading", name=subject, exact=True)).to_be_visible()


def commission_input(page):
    return page.get_by_role("textbox", name="Commission (USD), row 1", exact=True)


async def manual_work(page, origin):
    await expect(page.get_by_role("heading", name="My Work")).to_be_visible()
    await page.get_by_role("link", name=re.compile("Needs review")).click()
    await expect(page.get_by_label("Statuses")).to_have_value("Needs review")
    await expect(page.get_by_role("link", name="HI-2026-10", exact=True)).to_be_visible()
    await expect(page.get_by_role("link", name=SAMPLE_RECORD, exact=True)).to_be_hidden()

    await navigation(page).get_by_role("link", name="Mail", exact=True).click()
    await page.get_by_label("Messages", exact=True).select_option(value="")
    await page.get_by_role("searchbox", name="Search subject or sender").fill("libertymutual-partners.com")
    await email(page, SAMPLE_EMAIL)
    viewer = page.locator(".attachment iframe")
    await expect(viewer).to_have_count(1)
    assert await viewer.get_attribute("src") is None
    await page.get_by_text("Attachment preview", exact=True).click()
    await expect(page.get_by_role("link", name="Open PDF")).to_be_visible()
    pdf_url = await page.get_by_role("link", name="Open PDF").get_attribute("href")
    await expect(viewer).to_be_visible()
    await expect(viewer).to_have_attribute("src", re.compile(re.escape(pdf_url) + r"(?:#.*)?$"))
    await page.get_by_text("Extracted text", exact=True).click()
    await expect(page.get_by_text("Policy Number Policyholder Name", exact=False)).to_be_visible()
    pdf = await page.request.get(origin + pdf_url)
    assert pdf.status == 200 and pdf.headers["content-type"] == "application/pdf"

    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await expect(page.get_by_role("heading", name=SAMPLE_RECORD, exact=True)).to_be_visible()
    await page.get_by_role("button", name="Policy Lines", exact=True).click()
    await expect(commission_input(page)).to_have_value("153.60")
    await commission_input(page).fill("153.71")
    await page.get_by_role("button", name="Save statement").click()
    await expect(page.get_by_role("status")).to_have_text("Save acknowledged")
    await page.reload()
    await expect(commission_input(page)).to_have_value("153.71")
    await expect(page.get_by_text("Saved", exact=True)).to_be_visible()
    await page.get_by_role("button", name="Activity", exact=True).click()
    await expect(page.get_by_text("Saved by Operator")).to_be_visible()
    await page.get_by_role("button", name="Source Email", exact=True).click()
    await page.get_by_role("link", name="Open source email").click()
    await expect(page.get_by_role("heading", name=SAMPLE_EMAIL, exact=True)).to_be_visible()
    await expect(page.get_by_role("searchbox", name="Search subject or sender")).to_have_value("libertymutual-partners.com")
    await page.get_by_role("button", name="Mark as unread").click()
    await expect(page.get_by_role("button", name="Mark as read")).to_be_visible()

    await navigation(page).get_by_role("link", name="Commission Reconciliation").click()
    await page.get_by_role("searchbox", name="Search statements or carriers").fill("LM-2026")
    await page.get_by_label("Carriers", exact=True).select_option("Liberty Mutual Partners")
    await page.get_by_label("Periods").select_option("2026-11")
    await page.get_by_label("Statuses").select_option("Saved")
    await page.get_by_role("link", name=SAMPLE_RECORD, exact=True).click()
    await page.get_by_role("link", name="Back to statements").click()
    await expect(page.get_by_role("searchbox", name="Search statements or carriers")).to_have_value("LM-2026")
    await expect(page.get_by_label("Carriers", exact=True)).to_have_value("Liberty Mutual Partners")
    await expect(page.get_by_label("Periods")).to_have_value("2026-11")
    await expect(page.get_by_label("Statuses")).to_have_value("Saved")
    await expect(page.get_by_role("link", name=SAMPLE_RECORD, exact=True)).to_have_attribute("aria-current", "true")
    print("PASS home queues, inbox search and read state, PDF, manual save and reload, source link and preserved table state")


async def other_modules(page):
    await navigation(page).get_by_role("link", name="Accounts Payable", exact=True).click()
    await page.get_by_role("searchbox", name="Search invoices, suppliers, or POs").fill("PO-55210")
    await page.get_by_role("link", name="INV-88213", exact=True).click()
    await expect(page.get_by_text("$2,495.36 USD", exact=True)).to_be_visible()
    await page.get_by_role("link", name="Open source email").click()
    await page.get_by_role("link", name="Open invoice", exact=True).click()
    await expect(page.get_by_role("heading", name="INV-88213", exact=True)).to_be_visible()

    await navigation(page).get_by_role("link", name="Refund Requests", exact=True).click()
    await page.get_by_role("searchbox", name="Search requests, customers, or orders").fill("58291")
    await page.get_by_role("link", name="RF-58291", exact=True).click()
    await expect(page.get_by_text("$86.39 USD", exact=True)).to_be_visible()
    await page.get_by_role("link", name="Open source email").click()
    await page.get_by_role("link", name="Open refund request", exact=True).click()
    await expect(page.get_by_role("heading", name="RF-58291", exact=True)).to_be_visible()
    print("PASS Accounts Payable and Refund Requests queues, search, details and bidirectional email links")


async def approve_work(page, origin):
    await page.goto(origin + "/mail/scenario_08")
    await expect(page.get_by_role("heading", name=re.compile("New Partner Rewards Program"))).to_be_visible()
    await expect(page.locator("#handover")).to_have_count(0)
    await page.goto(origin + "/mail/scenario_09")
    await expect(page.get_by_role("heading", name="Policy Renewal Notice — Action Required")).to_be_visible()
    await expect(page.locator("#handover")).to_have_count(0)

    await page.goto(origin + "/mail/scenario_05")
    await page.get_by_role("button", name="Reject", exact=True).click()
    await expect(page.get_by_role("status")).to_have_text("Suggestion rejected.")
    await page.get_by_role("link", name="Open reconciliation").click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "0")
    await page.get_by_role("button", name="Activity", exact=True).click()
    await expect(page.get_by_text("No saves recorded yet.")).to_be_visible()

    await page.goto(origin + "/mail/scenario_04")
    await page.get_by_role("button", name="Accept", exact=True).click()
    await expect(page.get_by_role("status")).to_contain_text("Verified in ERP · 12 policy lines · $2,052.53 USD")
    await page.get_by_role("link", name="Open saved statement").click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "1")
    await page.get_by_role("button", name="Activity", exact=True).click()
    await expect(page.get_by_text("Saved by Assistant")).to_be_visible()

    await page.goto(origin + "/mail/scenario_05")
    await page.get_by_role("button", name="Edit", exact=True).click()
    await commission_input(page).fill("82.01")
    await page.get_by_role("button", name="Confirm changes").click()
    await expect(page.get_by_role("status")).to_contain_text("Verified in ERP · 8 policy lines · $1,008.33 USD")
    await page.get_by_role("link", name="Open saved statement").click()
    await expect(commission_input(page)).to_have_value("82.01")
    print("PASS quiet, clarification, rejection, direct and edited approvals, saved rows and assistant activity")


async def stale_approval(page, origin):
    await page.goto(origin + "/mail/scenario_07")
    await expect(page.get_by_role("button", name="Accept", exact=True)).to_be_visible()
    manual = await page.context.new_page()
    try:
        await manual.goto(origin + STATEMENTS + "/NG-2026-11?tab=policy-lines")
        await commission_input(manual).fill("163.81")
        await manual.get_by_role("button", name="Save statement").click()
        await expect(manual.get_by_role("status")).to_have_text("Save acknowledged")
        await page.get_by_role("button", name="Accept", exact=True).click()
        await expect(page.get_by_role("status")).to_contain_text("The statement changed")
        await manual.reload()
        await expect(commission_input(manual)).to_have_value("163.81")
        await expect(manual.locator("#statement-record")).to_have_attribute("data-revision", "1")
    finally:
        await manual.close()
    print("PASS stale approval leaves a newer manual revision intact")


async def missing_persistence(page, origin):
    snapshot = await (await page.request.get(origin + "/api/workspace")).json()
    record = next(record for record in snapshot["records"] if record["id"] == "HI-2026-10")
    fake = deepcopy(record)
    fake["revision"] += 1
    url = "**/api/statements/HI-2026-10"

    async def acknowledge_without_saving(route):
        await route.fulfill(json=fake)

    await page.context.route(url, acknowledge_without_saving)
    try:
        await page.goto(origin + "/mail/scenario_06")
        await page.get_by_role("button", name="Accept", exact=True).click()
        await expect(page.get_by_role("status")).to_contain_text("Verification failed")
        await page.get_by_role("link", name="Open statement", exact=True).click()
        await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "0")
    finally:
        await page.context.unroute(url, acknowledge_without_saving)
    print("PASS save acknowledgement without persistence is reported as failure")


async def scroll_full_inbox(page, origin):
    workspace = await (await page.request.get(origin + "/api/workspace")).json()
    message_count = len(workspace["emails"])
    for width in (1024, 390):
        await page.set_viewport_size({"width": width, "height": 560})
        await page.goto(origin + "/mail?read=unread")
        await page.reload()
        queue = page.get_by_role("region", name="Shared inbox")
        messages = queue.get_by_role("list")
        await expect(queue.get_by_text(f"{message_count} messages", exact=True)).to_be_visible()
        await expect(messages.get_by_text("Unread", exact=True)).to_have_count(message_count)

        last = messages.get_by_role("listitem").last.get_by_role("link")
        await expect(last).to_contain_text("Oct commission figures")
        await expect(last).not_to_be_in_viewport()
        await queue.get_by_role("searchbox").hover()
        await page.mouse.wheel(0, 3200)
        await expect(last).to_be_in_viewport(ratio=1)
        await last.click()
        await expect(page.get_by_role("heading", name="Oct commission figures", exact=True)).to_be_visible()
        await page.get_by_role("button", name="Mark as unread", exact=True).click()

    print("PASS refreshed unread inbox scrolls to and opens the last email on both widths")


async def scroll_long_email(page, origin):
    for width in (1200, 390):
        await page.set_viewport_size({"width": width, "height": 620})
        await page.goto(origin + "/mail/scenario_01")
        await page.get_by_text("Attachment preview", exact=True).click()
        await page.get_by_text("Extracted text", exact=True).click()
        await page.get_by_text("Review proposed policy lines", exact=True).click()

        for selector in (".mail-results", ".attachment pre", "#preview-lines"):
            panel = page.locator(selector)
            assert await panel.evaluate(
                "element => element.scrollHeight <= element.clientHeight + 1"
            ), f"{selector} clips vertical content at width {width}"

        preview = page.locator(".attachment pre")
        assert await preview.evaluate(
            "element => element.scrollWidth <= element.clientWidth + 1"
        ), f"Attachment text overflows horizontally at width {width}"
        await preview.evaluate("element => element.scrollIntoView({block: 'start'})")
        bounds = await preview.bounding_box()
        assert bounds is not None
        await page.mouse.move(bounds["x"] + 20, bounds["y"] + 50)
        before = await page.evaluate("window.scrollY")
        await page.mouse.wheel(0, 240)
        await page.wait_for_function("before => window.scrollY > before", arg=before)
        await page.mouse.wheel(0, 3200)
        await expect(page.get_by_role("button", name="Accept", exact=True)).to_be_in_viewport()
        if width == 1200:
            for name in ("My Work", "Refund Requests"):
                await expect(navigation(page).get_by_role("link", name=name, exact=True)).to_be_in_viewport(ratio=1)
        if width == 390:
            await page.get_by_role("link", name="Back to inbox").click()
            await expect(page.get_by_role("searchbox", name="Search subject or sender")).to_be_in_viewport()

    print("PASS desktop and narrow mail scroll from open attachment through the full proposal")


async def replay(page, origin):
    await scroll_full_inbox(page, origin)
    await scroll_long_email(page, origin)
    await page.set_viewport_size({"width": 1280, "height": 720})
    await page.goto(origin + "/")
    await manual_work(page, origin)
    await other_modules(page)
    await approve_work(page, origin)
    await stale_approval(page, origin)
    await missing_persistence(page, origin)
