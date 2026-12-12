"""Exercise native-panel decisions against Cedarbridge's real browser controls."""
from copy import deepcopy
from urllib.parse import urlsplit

from playwright.async_api import expect


class RecordingPanel:
    def __init__(self):
        self.state = {}
        self.states = []
        self.pointer = []
        self.now = 0

    def send(self, state):
        if state["mode"] == "pointer":
            self.pointer.append(state["pointer"]["phase"])
        else:
            self.state = state
            self.states.append(state)

    async def open(self, page, origin, controller, case, *, attachment=True):
        await page.goto(origin + "/mail/" + case)
        await expect(page.get_by_role("article", name="Message")).to_be_visible()
        await expect(page.locator("#handover")).to_have_count(0)
        await controller.observe()
        assert self.state["mode"] == "idle"
        if attachment:
            await page.get_by_text("Attachment preview", exact=True).click()
            await controller.observe()
            assert self.state["mode"] == "idle"
        self.now += 0.8
        await controller.observe()


async def replay(page, origin, controller, panel):
    await expect(page.get_by_role("heading", name="My Work")).to_be_visible()
    await controller.observe()
    assert panel.state["mode"] == "idle"
    await panel.open(page, origin, controller, "scenario_08")
    assert panel.state["mode"] == "idle"
    await panel.open(page, origin, controller, "scenario_09")
    assert panel.state["mode"] == "idle"
    print("PASS renewal and marketing messages stay quiet")

    await panel.open(page, origin, controller, "scenario_01")
    assert panel.state["title"] == "Prepare commission statement", panel.state
    assert panel.state["confidence"] == 85
    assert "LM-80421761" in panel.state["evidence"]
    assert "LM-2026-11-184 · 15 policy lines · $2,442.69 USD" == panel.state["subtitle"]
    assert len(panel.state["editableRows"]) == 15
    print("PASS the orb shows confidence, evidence and all proposed rows")

    await panel.open(page, origin, controller, "scenario_11", attachment=False)
    assert panel.state["mode"] == "question"
    choices = {choice["id"]: choice["title"] for choice in panel.state["choices"]}
    assert choices == {"statement": "Reconcile commissions", "invoice": "Review invoice"}
    offer_id = panel.state["id"]
    await controller.approve(offer_id)
    await controller.choose(offer_id, "refund")
    assert panel.state["mode"] == "question" and page.url.endswith("/mail/scenario_11")
    controller.dismiss(offer_id)
    await controller.choose(offer_id, "invoice")
    assert panel.state["mode"] == "idle" and page.url.endswith("/mail/scenario_11")
    controller.dismissed.clear()
    await panel.open(page, origin, controller, "scenario_11", attachment=False)
    await controller.choose(panel.state["id"], "invoice")
    assert urlsplit(page.url).path == "/finance/payables/INV-88213", (page.url, panel.state)
    assert panel.state["title"] == "Invoice opened"
    snapshot = await (await page.request.get(origin + "/api/workspace")).json()
    statement = next(record for record in snapshot["records"] if record["id"] == "HI-2026-11")
    assert statement["revision"] == 0

    await panel.open(page, origin, controller, "scenario_11", attachment=False)
    await controller.choose(panel.state["id"], "statement")
    assert panel.state["mode"] == "offer" and "$202.15" in panel.state["subtitle"]
    assert page.url.endswith("/mail/scenario_11")
    await controller.approve(panel.state["id"])
    assert panel.state["title"] == "Saved and verified"
    await page.get_by_role("link", name="Open reconciliation").click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "1")
    print("PASS the closeout email offers two choices and executes only the selected branch")

    for case, route, record_id in [
        ("scenario_02", "/finance/payables/", "INV-88213"),
        ("scenario_03", "/service/refunds/", "RF-58291"),
    ]:
        await panel.open(page, origin, controller, case)
        assert panel.state["mode"] == "offer" and record_id in panel.state["subtitle"]
        approval = panel.state["id"]
        assert "/mail/" in page.url
        await controller.approve(approval)
        await expect(page.get_by_role("heading", name=record_id, exact=True)).to_be_visible()
        assert route + record_id in page.url
        assert panel.state["mode"] == "receipt"
        await controller.approve(approval)
        await page.get_by_role("link", name="Open source email").click()
        await expect(page.get_by_role("article", name="Message")).to_be_visible()
    print("PASS native invoice and refund review handoffs, including return to source")

    await panel.open(page, origin, controller, "scenario_04")
    assert panel.state["mode"] == "offer" and "$2,052.53" in panel.state["subtitle"]
    assert await page.evaluate("typeof window.applyApprovedStatement") == "undefined"
    controller.pointer_delay = 0.001
    await controller.approve(panel.state["id"])
    assert "Verified in ERP" in panel.state["detail"]
    controller.pointer_delay = 0
    assert panel.state["mode"] == "receipt" and "Saved and verified" in panel.state["title"]
    assert any(state.get("orbMode") == "typing" for state in panel.states)
    assert "click" in panel.pointer
    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "1")
    print("PASS native commission approval uses browser controls, saves, and verifies the revision")

    await panel.open(page, origin, controller, "scenario_05")
    offer = panel.state["id"]
    proposed = deepcopy(panel.state["editableRows"])
    controller.begin_edit(offer)
    proposed[0][4] = "invalid"
    await controller.approve(offer, proposed)
    assert panel.state["id"] == offer
    assert "two decimal places" in panel.state["detail"]
    assert controller.editing
    proposed[0][4] = "82.01"
    await controller.approve(offer, proposed)
    assert "$1,008.33 USD" in panel.state["detail"]
    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await page.get_by_role("button", name="Policy Lines", exact=True).click()
    await expect(page.get_by_role("textbox", name="Commission (USD), row 1", exact=True)).to_have_value("82.01")
    print("PASS editing and correcting rows happen in the orb before Cedarbridge saves them")

    snapshot = await (await page.request.get(origin + "/api/workspace")).json()
    record = next(record for record in snapshot["records"] if record["id"] == "HI-2026-10")
    acknowledged = deepcopy(record)
    acknowledged["revision"] += 1
    await page.context.route("**/api/statements/HI-2026-10", lambda route: route.fulfill(json=acknowledged))
    try:
        await panel.open(page, origin, controller, "scenario_06", attachment=False)
        assert "$562.75" in panel.state["subtitle"] and len(panel.state["editableRows"]) == 5
        assert all(row[2:4] == ["", ""] for row in panel.state["editableRows"])
        await controller.approve(panel.state["id"])
        assert "Verification failed" in panel.state["detail"]
        assert panel.state["title"] == "Save could not be verified"
    finally:
        await page.context.unroute("**/api/statements/HI-2026-10")
    print("PASS native verifier reports an acknowledged save without persistence")

    await page.goto(origin + "/mail")
    await controller.observe()
    await panel.open(page, origin, controller, "scenario_06", attachment=False)
    await controller.approve(panel.state["id"])
    assert "5 policy lines · $562.75 USD" in panel.state["detail"]
    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "1")
    print("PASS the inline October statement opens and saves through the orb alone")

    await panel.open(page, origin, controller, "scenario_07")
    offer = panel.state["id"]
    manual = await page.context.new_page()
    try:
        await manual.goto(origin + "/finance/reconciliation/NG-2026-11?tab=policy-lines")
        await manual.get_by_role("textbox", name="Commission (USD), row 1", exact=True).fill("163.81")
        await manual.get_by_role("button", name="Save statement").click()
        await expect(manual.get_by_role("status")).to_have_text("Save acknowledged")
        await page.bring_to_front()
        await controller.approve(offer)
        assert panel.state["title"] == "Review the current statement"
        await manual.reload()
        await expect(manual.get_by_role("textbox", name="Commission (USD), row 1", exact=True)).to_have_value("163.81")
    finally:
        await manual.close()
    print("PASS native approval preserves a concurrent manual revision")

    await panel.open(page, origin, controller, "scenario_01")
    click = controller.click

    async def change_policy_lines(control, title, **kwargs):
        if title == "Saving the statement…":
            erp = page.context.pages[-1]
            await erp.get_by_role("textbox", name="Commission (USD), row 1", exact=True).fill("153.61")
        return await click(control, title, **kwargs)

    controller.click = change_policy_lines
    try:
        await controller.approve(panel.state["id"])
        assert "policy lines changed before saving" in panel.state["detail"]
        await page.get_by_role("link", name="Open reconciliation", exact=True).click()
        await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "0")
    finally:
        controller.click = click
    print("PASS the companion refuses to save a policy line changed during execution")

    await controller.observe()
    await panel.open(page, origin, controller, "scenario_01")
    offer = panel.state["id"]
    controller.dismiss(offer)
    await controller.approve(offer)
    await controller.observe()
    assert panel.state["mode"] == "idle"
    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "0")
    print("PASS rejecting the orb suggestion leaves the statement untouched")


async def replay_workbook(page, origin, controller, panel, expected):
    from live_statement import canonical_rows

    live = controller.workspace.live
    expected_rows = canonical_rows(expected["rows"])
    original_revision, original_sheet = live.snapshot()
    assert original_sheet["rows"] == 0, "Use a fresh workbook for the replay."
    await panel.open(page, origin, controller, live.email["id"])
    assert panel.state["mode"] == "offer"
    assert panel.state["editableRows"] == expected_rows
    assert expected["total"] in panel.state["subtitle"]
    assert live.snapshot() == (original_revision, original_sheet)
    print("PASS PDF preview matched the expected policy lines; the workbook is still blank")

    snapshot = await (await page.request.get(origin + "/api/workspace")).json()
    record = next(record for record in snapshot["records"] if record["id"] == live.record_id)
    acknowledgement = {**record, "sheet": live.sheet, "revision": 1, "status": "Saved"}
    save_route = "**/api/statements/" + live.record_id
    await page.context.route(save_route, lambda route: route.fulfill(json=acknowledgement))
    try:
        await controller.approve(panel.state["id"])
        assert panel.state["title"] == "Save could not be verified", panel.state
        assert live.snapshot() == (original_revision, original_sheet)
        if controller.tracing:
            assert controller.trace_url, "The failure trace could not be exported."
    finally:
        await page.context.unroute(save_route)
    print("PASS a save acknowledgement without a persisted workbook is reported as a failure")

    await page.goto(origin + "/mail")
    await controller.observe()
    await panel.open(page, origin, controller, live.email["id"])
    await controller.approve(panel.state["id"])
    assert panel.state["title"] == "Saved and verified", panel.state
    assert "Verified in ERP and workbook" in panel.state["detail"]
    assert "click" in panel.pointer and any(state.get("orbMode") == "typing" for state in panel.states)
    new_revision, saved = live.snapshot()
    assert new_revision != original_revision and saved["entries"] == expected_rows
    assert "$" + saved["total"] == expected["total"]

    await page.get_by_role("link", name="Open reconciliation", exact=True).click()
    await expect(page.locator("#statement-record")).to_have_attribute("data-revision", "1")
    await page.get_by_role("button", name="Policy Lines", exact=True).click()
    actual_rows = await page.locator("#policy-lines tbody tr").evaluate_all(
        "rows => rows.map(row => Array.from(row.querySelectorAll('input'), field => field.value))"
    )
    assert actual_rows == expected_rows
    print(f"PASS Cedarbridge and Excel both reopened with {saved['rows']} policy lines and ${saved['total']} USD")


async def replay_standalone(page, origin, controller, panel):
    await panel.open(page, origin, controller, "scenario_12", attachment=False)
    assert panel.state["mode"] == "idle"
    for filename, record, total in [
        ("october-commission.pdf", "HLI-2026-10", "$562.75"),
        ("november-commission.pdf", "HLI-2026-11", "$202.15"),
    ]:
        await page.get_by_text(filename, exact=True).click()
        viewer = page.locator(".attachment[open] iframe")
        await expect(viewer).to_be_visible()
        await expect(viewer).to_have_attribute("src", f"/attachments/scenario_12/{filename}#view=FitH&navpanes=0")
        await controller.observe()
        assert panel.state["mode"] == "idle"
        panel.now += 0.8
        await controller.observe()
        assert panel.state["mode"] == "offer" and total in panel.state["subtitle"]
        assert record in panel.state["subtitle"]
        await controller.approve(panel.state["id"])
        assert panel.state["title"] == "Saved and verified"
        saved = controller.workspace.records[record]
        assert saved["revision"] == 1 and "$" + saved["sheet"]["total"] == total
        if record == "HLI-2026-10":
            assert controller.workspace.records["HLI-2026-11"]["sheet"]["rows"] == 0

    await page.get_by_text("administrative-services-invoice.pdf", exact=True).click()
    await controller.observe()
    panel.now += 0.8
    await controller.observe()
    assert panel.state["mode"] == "offer"
    await controller.approve(panel.state["id"])
    assert panel.state["title"] == "Invoice compared with purchase order"
    assert "$80.00" in panel.state["detail"]
    assert page.url.endswith("/finance/payables/HLI-INV-2026-11")
    print("PASS Harborline stays quiet until a document opens and handles each selected record independently")

    async def open_refund(*, verify_receipt, observe_receipt=True):
        await page.goto(origin + "/mail/scenario_13")
        await expect(page.get_by_role("article", name="Message")).to_be_visible()
        await expect(page.locator("#inbox").get_by_text("Refund request - broken blender", exact=False)).to_have_count(0)
        await controller.observe()
        assert panel.state["mode"] == "idle"
        if verify_receipt:
            await page.get_by_text("Attachment preview", exact=True).click()
            if observe_receipt:
                await controller.observe()
                assert panel.state["mode"] == "idle"
        await page.get_by_role("link", name="Open refund request", exact=True).click()
        await expect(page.get_by_role("heading", name="RF-58291", exact=True)).to_be_visible()
        await controller.observe()
        panel.now += 0.8
        await controller.observe()

    await open_refund(verify_receipt=False)
    assert panel.state["mode"] == "idle"
    await open_refund(verify_receipt=True, observe_receipt=False)
    assert panel.state.get("title") == "Order and amount verified", panel.state
    assert {item["id"] for item in panel.state["choices"]} == {"request_photos", "prepare_review_draft"}
    offer_id = panel.state["id"]
    panel.now += 3
    await controller.approve(offer_id)
    await controller.choose(offer_id, "invalid")
    await controller.observe()
    assert panel.state["id"] == offer_id and controller.refund_draft is None
    controller.dismiss(offer_id)
    await controller.choose(offer_id, "request_photos")
    assert panel.state["mode"] == "idle" and controller.refund_draft is None

    for choice, draft_id, snippet in [
        ("request_photos", "photo_request_58291", "reply with a clear photo"),
        ("prepare_review_draft", "refund_review_58291", "Pending operator review"),
    ]:
        controller.dismissed.clear()
        controller.refund_draft = None
        await open_refund(verify_receipt=True)
        await controller.choose(panel.state["id"], choice)
        assert panel.state["mode"] == "handoff" and snippet in panel.state["preview"]
        assert controller.refund_draft["draft_id"] == draft_id
        assert controller.workspace.records["RF-58291"]["status"] == "New"
    print("PASS refund waits for verified evidence and a choice, supports cancellation, and drafts only the chosen branch")
