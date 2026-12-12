"""The plumbing between the page and Python.

`Bridge` serves a directory over HTTP, opens it in Chromium, injects the capture
script and the overlay into every page, and passes messages both ways:

    bridge = Bridge(repo_root)
    await bridge.start()
    bridge.on_event(lambda event: ...)   # encore.schema.PageEvent
    bridge.on_ui(lambda msg: ...)        # {"kind": "ui", "action": ..., "value": ...}
    page = await bridge.open("/site/index.html?case=544-selene-hoodie")
    await bridge.ui({"mode": "offer", "title": "..."})
    await bridge.stop()

See docs/contracts.md sections 1, 3 and 4.
"""

from __future__ import annotations

import asyncio
import functools
import http.server
import inspect
import json
import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, Playwright, Video, async_playwright
from playwright.async_api import Error as PlaywrightError
from pydantic import BaseModel, ValidationError

from encore.schema import PageEvent, UiMessage

log = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = Path(__file__).resolve().parent / "web"
ADAPTER_DIR = WEB_DIR / "adapters"  # one script per page that lacks data-encore markup
OVERLAY_DIR = REPO_ROOT / "overlay"  # the real overlay, used when its files are non-empty
VIEWPORT = {"width": 1280, "height": 860}

EventCallback = Callable[[PageEvent], Any]
UiCallback = Callable[[dict[str, Any]], Any]

_CSS_INIT = """(() => {
  const css = %s;
  const add = () => {
    if (document.getElementById('encore-style')) return true;
    const parent = document.head || document.documentElement;
    if (!parent) return false;
    const style = document.createElement('style');
    style.id = 'encore-style';
    style.textContent = css;
    parent.appendChild(style);
    return true;
  };
  if (add()) return;
  const observer = new MutationObserver(() => { if (add()) observer.disconnect(); });
  observer.observe(document, { childList: true, subtree: true });
})();"""

_SET_ACTING = """(flag) => {
  window.__encoreActing = flag;
  try { sessionStorage.setItem('__encoreActing', flag ? '1' : '0'); } catch (e) {}
}"""

# Never wait forever on an overlay whose cursor promise does not settle.
_CURSOR = """(p) => Promise.race([
  Promise.resolve(window.encore.cursor(p)).then(() => true),
  new Promise((resolve) => setTimeout(() => resolve(false), 2000)),
])"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")  # edits show up on reload
        super().end_headers()


class _QuietServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        log.debug("static server: request from %s failed", client_address, exc_info=True)


def _read(path: Path) -> str:
    """The file's text, or "" when it is missing or blank."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    return text if text.strip() else ""


class Bridge:
    """One Chromium tab on a locally served directory, wired to Python."""

    def __init__(self, root: Path, headless: bool = False, adapter: str | None = None,
                 record_dir: Path | None = None) -> None:
        self.root = Path(root).resolve()
        self.headless = headless
        # When set, the tab is recorded as a video into this folder (see `video_path`).
        self.record_dir = Path(record_dir).resolve() if record_dir is not None else None
        self._video: Video | None = None  # kept after stop(), so the path can still be read
        # Optional script that tags a page that has no data-encore markup of its own.
        self._adapter_path = ADAPTER_DIR / f"{adapter}.js" if adapter else None
        if self._adapter_path is not None and not self._adapter_path.is_file():
            raise FileNotFoundError(f"missing adapter script: {self._adapter_path}")
        self._server: _QuietServer | None = None
        self._server_thread: threading.Thread | None = None
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._event_callbacks: list[EventCallback] = []
        self._ui_callbacks: list[UiCallback] = []
        self._tasks: set[asyncio.Future[Any]] = set()

    # ------------------------------------------------------------ lifecycle

    async def start(self) -> Bridge:
        if self._playwright is not None:
            return self
        if not self.root.is_dir():
            raise FileNotFoundError(f"Bridge root is not a directory: {self.root}")
        self._start_server()
        try:
            self._playwright = await async_playwright().start()
            options: dict[str, Any] = {"headless": self.headless}
            channel = os.environ.get("ENCORE_BROWSER_CHANNEL")
            if channel:
                options["channel"] = channel
            self._browser = await self._playwright.chromium.launch(**options)
            context_options: dict[str, Any] = {"viewport": dict(VIEWPORT)}
            if self.record_dir is not None:
                context_options["record_video_dir"] = str(self.record_dir)
                context_options["record_video_size"] = dict(VIEWPORT)
            self._context = await self._browser.new_context(**context_options)
            await self._context.expose_binding("__encoreSend", self._on_send)
            for script in self._init_scripts():
                await self._context.add_init_script(script=script)
            self._page = await self._context.new_page()
            self._video = self._page.video  # None unless recording is on
            self._page.on("pageerror", lambda error: log.warning("page error: %s", error))
        except BaseException:
            await self.stop()
            raise
        return self

    async def stop(self) -> None:
        current = asyncio.current_task()
        pending = [task for task in self._tasks if task is not current and not task.done()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

        for name in ("_context", "_browser"):
            target = getattr(self, name)
            setattr(self, name, None)
            if target is not None:
                try:
                    await target.close()
                except Exception:
                    log.debug("closing %s failed", name, exc_info=True)
        self._page = None
        playwright, self._playwright = self._playwright, None
        if playwright is not None:
            try:
                await playwright.stop()
            except Exception:
                log.debug("stopping playwright failed", exc_info=True)

        server, self._server = self._server, None
        thread, self._server_thread = self._server_thread, None
        if server is not None:
            await asyncio.to_thread(server.shutdown)
            server.server_close()
        if thread is not None:
            await asyncio.to_thread(thread.join, 2)

    async def __aenter__(self) -> Bridge:
        return await self.start()

    async def __aexit__(self, *exc: Any) -> None:
        await self.stop()

    def _start_server(self) -> None:
        handler = functools.partial(_QuietHandler, directory=str(self.root))
        self._server = _QuietServer(("127.0.0.1", 0), handler)
        self._server_thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.05},
            name="encore-static-server",
            daemon=True,
        )
        self._server_thread.start()

    def _init_scripts(self) -> list[str]:
        """Styles first, then the real overlay (if any), the fallback, the adapter (if any), and capture."""
        fallback_css = _read(WEB_DIR / "fallback_overlay.css")
        real_css = _read(OVERLAY_DIR / "overlay.css")
        real_js = _read(OVERLAY_DIR / "overlay.js")
        # The fallback rules only match the fallback's own root class, so they stay in
        # as a safety net for whenever the fallback card ends up being the one shown.
        css = real_css + "\n" + fallback_css if real_css else fallback_css
        scripts = [_CSS_INIT % json.dumps(css)]
        if real_js:
            scripts.append(real_js)
        paths = [WEB_DIR / "fallback_overlay.js", WEB_DIR / "capture.js"]
        if self._adapter_path is not None:
            paths.insert(1, self._adapter_path)  # the page is tagged before capture reads it
        for path in paths:
            source = _read(path)
            if not source:
                raise FileNotFoundError(f"missing injected script: {path}")
            scripts.append(source)
        return scripts

    # ------------------------------------------------------------ accessors

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Bridge is not started; call `await bridge.start()` first")
        return self._page

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("Bridge is not started; call `await bridge.start()` first")
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    async def video_path(self) -> Path | None:
        """Where the recording of the tab is, or None when recording is off.

        Call this after `stop()`: Playwright only finishes writing the file when the
        browser context closes. The file name is chosen by Playwright.
        """
        if self._video is None:
            return None
        return Path(await self._video.path())

    async def open(self, path: str = "/") -> Page:
        """Navigate to `base_url + path` and return the page once it has settled."""
        if not path.startswith("/"):
            path = "/" + path
        page = self.page
        await page.goto(self.base_url + path, wait_until="load")
        try:  # let a page that fetches its data finish rendering
            await page.wait_for_load_state("networkidle", timeout=3000)
        except PlaywrightError:
            pass
        return page

    # ------------------------------------------------------- page -> Python

    def on_event(self, callback: EventCallback) -> EventCallback:
        """Call `callback(PageEvent)` for every page event. Sync or async."""
        self._event_callbacks.append(callback)
        return callback

    def on_ui(self, callback: UiCallback) -> UiCallback:
        """Call `callback(dict)` for every overlay message. Sync or async."""
        self._ui_callbacks.append(callback)
        return callback

    def _on_send(self, source: Any, msg: Any = None) -> None:
        """Receives `window.__encoreSend(msg)`. Must never raise into the page."""
        try:
            if not isinstance(msg, dict):
                log.warning("ignoring page message that is not an object: %r", msg)
                return
            kind = msg.get("kind") or ("ui" if "action" in msg else "event")
            if kind == "ui":
                self._dispatch(self._ui_callbacks, dict(msg))
            elif kind == "event":
                event = self._parse_event(msg)
                if event is not None:
                    self._dispatch(self._event_callbacks, event)
            else:
                log.warning("ignoring page message of unknown kind %r", kind)
        except Exception:
            log.exception("failed to handle page message %r", msg)

    def _parse_event(self, msg: dict[str, Any]) -> PageEvent | None:
        data = dict(msg)
        data["kind"] = "event"
        data.setdefault("type", "unknown")
        if data.get("value") is not None and not isinstance(data["value"], str):
            data["value"] = str(data["value"])
        try:
            return PageEvent.model_validate(data)
        except ValidationError as error:
            bad = {str(item["loc"][0]) for item in error.errors() if item.get("loc")}
            log.warning("page event has unusable fields %s; using defaults for them", sorted(bad))
            for key in bad:
                data.pop(key, None)
            data.setdefault("type", "unknown")
            try:
                return PageEvent.model_validate(data)
            except ValidationError:
                log.exception("dropping page event that cannot be parsed: %r", msg)
                return None

    def _dispatch(self, callbacks: list[Callable[[Any], Any]], payload: Any) -> None:
        """Run callbacks in registration order. Async ones run as their own tasks,
        started in arrival order, so a slow callback does not hold back later messages."""
        for callback in list(callbacks):
            try:
                result = callback(payload)
            except Exception:
                log.exception("encore callback %s failed", _name(callback))
                continue
            if inspect.isawaitable(result):
                task = asyncio.ensure_future(self._guard(callback, result))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    @staticmethod
    async def _guard(callback: Callable[[Any], Any], awaitable: Any) -> None:
        try:
            await awaitable
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("encore callback %s failed", _name(callback))

    # ------------------------------------------------------- Python -> page

    async def ui(self, msg: UiMessage | dict[str, Any]) -> None:
        """Show or update the overlay: `window.encore.ui(msg)`."""
        payload = msg.model_dump(exclude_none=True) if isinstance(msg, BaseModel) else dict(msg)
        await self.page.evaluate("(m) => { window.encore.ui(m); }", payload)

    async def cursor_to(self, x: float, y: float, label: str = "Agent") -> None:
        """Move the drawn cursor to viewport point (x, y); returns when it has arrived."""
        await self.page.evaluate(_CURSOR, {"x": x, "y": y, "label": label})

    async def set_acting(self, flag: bool) -> None:
        """While set, page events are reported with `actor == "agent"`.

        The flag lives in the page (and in sessionStorage, so it survives navigation).
        """
        await self.page.evaluate(_SET_ACTING, bool(flag))

    async def facts(self) -> dict[str, Any]:
        """What is visible on the page right now: `window.__encoreFacts()`."""
        result = await self.page.evaluate("() => (window.__encoreFacts ? window.__encoreFacts() : null)")
        return result if isinstance(result, dict) else {}


def _name(callback: Any) -> str:
    return getattr(callback, "__qualname__", None) or repr(callback)
