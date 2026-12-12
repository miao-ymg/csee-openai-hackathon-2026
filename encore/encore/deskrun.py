"""Carry out the steps of a process on the page.

`carry_out` is used twice: with `PlainHands` by the scripted person that produces evaluation
traces and tests, and with the agent's real mouse and keyboard after a handover (handover.py).
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from encore.sop import Sop, Step, dig, fill, not_in_front


class StepFailed(Exception):
    """A step ran but the page did not show the result the process expects."""


class PlainHands:
    """Direct input through locators, with no pointer travel. For scripted runs."""

    def __init__(self, page: Any) -> None:
        self.page = page

    async def click(self, role: str, name: str) -> None:
        await self.page.get_by_role(role, name=name, exact=True).first.click()

    async def fill(self, label: str, value: str) -> None:
        await self.page.get_by_label(label, exact=True).first.fill(value)

    async def select(self, label: str, value: str) -> None:
        await self.page.get_by_label(label, exact=True).first.select_option(label=value)


async def context_of(bridge: Any) -> dict[str, Any]:
    return ((await bridge.facts()) or {}).get("context") or {}


async def listed(page: Any, table: str, cells: list[str]) -> bool:
    """Does the named table already have a row that contains all these cell texts?"""
    rows = await page.locator(f'table[aria-label="{table}"] tbody tr').evaluate_all(
        "rows => rows.map(r => Array.from(r.cells).map(c => c.textContent.trim()))")
    return any(all(cell in row for cell in cells) for row in rows)


async def wait_status(bridge: Any, text: str, timeout: float = 3.0) -> str:
    status = ""
    for _ in range(int(timeout / 0.1)):
        status = (await context_of(bridge)).get("status") or ""
        if text.lower() in status.lower():
            return status
        await asyncio.sleep(0.1)
    raise StepFailed(f"expected the page to say {text!r}, it says {status!r}")


async def run_step(hands: Any, bridge: Any, step: Step, values: dict[str, Any], rows: list[dict[str, str]],
                   pause: Callable[[], Awaitable[None]] | None = None) -> None:
    """One step of a process: go where it happens, do its actions (once per row for `each`)."""
    for row in (rows if step.each else [{}]):
        scope = values | row
        for name in not_in_front(step.at, await context_of(bridge)):
            await hands.click("button", name)
        if step.skip_if_listed and await listed(
                bridge.page, step.skip_if_listed[0], [fill(v, scope) for v in step.skip_if_listed[1:]]):
            continue  # the person already entered this one
        for action in step.do:
            verb, *parts = [fill(part, scope) for part in action]
            await getattr(hands, verb)(*parts)
        if pause:
            await pause()
    if step.expect_status:
        await wait_status(bridge, fill(step.expect_status, values))
    for name, path in step.learn.items():
        values[name] = dig(await context_of(bridge), path)


async def carry_out(hands: Any, bridge: Any, sop: Sop, values: dict[str, Any], rows: list[dict[str, str]],
                    skip: set[str] | None = None, after_step: Callable[[Step], Awaitable[None]] | None = None,
                    pause: Callable[[], Awaitable[None]] | None = None) -> dict[str, Any]:
    """Run every step not in `skip`, in order. Returns the values, including those learned on the way."""
    for step in sop.steps:
        if skip and step.id in skip:
            continue
        await run_step(hands, bridge, step, values, rows, pause)
        if after_step:
            await after_step(step)
    return values


def work_values(sop: Sop, values: dict[str, Any], rows: list[dict[str, str]]) -> dict[str, Any]:
    """Add the counts, the total and the reply text that plan lines and steps refer to."""
    money_field = next((f.id for f in reversed(sop.row_fields) if f.kind == "money"), None)
    total = sum(float(r.get(money_field) or 0) for r in rows) if money_field else 0.0
    out = values | {"n": len(rows), "total": f"{total:,.2f}"}
    out["reply_text"] = fill(sop.reply, out)
    return out
