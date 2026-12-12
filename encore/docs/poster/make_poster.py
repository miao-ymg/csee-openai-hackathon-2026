"""Render docs/poster/poster.html to an image with the project's Playwright.

    cd encore
    uv run python docs/poster/make_poster.py --title "ENCORE" \
        --tagline "It knows how this one ends." \
        --photo /path/to/photo.jpg --style noir --out out/poster/encore_noir.png

Without --photo the poster shows a marked placeholder. --size story gives the
1080 x 1920 variant. An --out ending in .jpg writes a JPEG instead of a PNG.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import mimetypes
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
PAGE = HERE / "poster.html"
OUT_DIR = HERE.parent.parent / "out" / "poster"

SIZES = {"poster": (1080, 1350), "story": (1080, 1920)}
STYLES = ("noir", "daylight")
DEFAULT_TAGLINES = {
    "ENCORE": "It knows how this one ends.",
    "FAST FORWARD": "One approval. The rest plays itself.",
}
FALLBACK_TAGLINE = "You start it. It finishes. You watch."
PLATFORM_ENV = "PLAYWRIGHT_HOST_PLATFORM_OVERRIDE"
PLATFORM_FALLBACK = "ubuntu24.04-x64"


def photo_data_url(photo: str) -> str:
    """Return the photo as a data URL so the page needs no file access."""
    if photo.startswith("data:"):
        return photo
    path = Path(photo).expanduser()
    if not path.is_file():
        raise SystemExit(f"photo not found: {path}")
    mime = mimetypes.guess_type(path.name)[0] or ""
    if not mime.startswith("image/") or mime in ("image/heic", "image/heif"):
        raise SystemExit(f"{path.name}: Chromium cannot show this format, export it as JPEG or PNG first")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def default_out(title: str, style: str, size: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "poster"
    suffix = "" if size == "poster" else f"_{size}"
    return OUT_DIR / f"{slug}_{style}{suffix}.png"


async def render(args: argparse.Namespace) -> Path:
    from playwright.async_api import Error as PlaywrightError
    from playwright.async_api import async_playwright

    width, height = SIZES[args.size]
    params = {
        "title": args.title,
        "tagline": args.tagline or DEFAULT_TAGLINES.get(args.title.strip().upper(), FALLBACK_TAGLINE),
        "style": args.style,
        "size": args.size,
        "tone": args.tone,
        "focus": args.focus,
    }
    if args.credits:
        params["credits"] = args.credits
    url = f"{PAGE.as_uri()}?{urlencode(params)}"
    photo = photo_data_url(args.photo) if args.photo else None

    out = Path(args.out) if args.out else default_out(args.title, args.style, args.size)
    out.parent.mkdir(parents=True, exist_ok=True)
    jpeg = out.suffix.lower() in (".jpg", ".jpeg")

    for attempt in (1, 2):
        async with async_playwright() as p:
            try:
                browser = await p.chromium.launch()
            except PlaywrightError:
                # The driver picks the browser build from the host platform when it
                # starts, so the override needs a fresh driver, hence the second pass.
                if attempt == 2 or os.environ.get(PLATFORM_ENV):
                    raise
                os.environ[PLATFORM_ENV] = PLATFORM_FALLBACK
                continue
            try:
                page = await browser.new_page(
                    viewport={"width": width, "height": height},
                    device_scale_factor=2,
                )
                await page.goto(url)
                if photo:
                    await page.evaluate("src => window.setPhoto(src)", photo)
                await page.evaluate("() => window.posterReady")
                shot = {"path": str(out), "type": "jpeg", "quality": 93} if jpeg else {"path": str(out), "type": "png"}
                await page.locator("#poster").screenshot(**shot)
            finally:
                await browser.close()
            return out
    raise RuntimeError("unreachable")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the team film poster.")
    parser.add_argument("--title", default="ENCORE")
    parser.add_argument("--tagline", default=None, help="one line; default depends on the title")
    parser.add_argument("--photo", default=None, help="team photo (JPEG/PNG/WebP); omit for the placeholder")
    parser.add_argument("--style", choices=STYLES, default="noir")
    parser.add_argument("--size", choices=sorted(SIZES), default="poster", help="poster 1080x1350, story 1080x1920")
    parser.add_argument("--credits", default=None, help="billing block, parts separated by ' · '")
    parser.add_argument("--focus", default="50% 35%", help="where the crop looks, CSS object-position")
    parser.add_argument("--tone", choices=("duotone", "natural"), default="duotone", help="photo treatment")
    parser.add_argument("--out", default=None, help="output file (.png or .jpg); default out/poster/<title>_<style>.png")
    args = parser.parse_args(argv)

    out = asyncio.run(render(args))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
