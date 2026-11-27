from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.utils.errors import WebsiteFetchError
from app.utils.validators import check_hostname, normalize_url, resolve_public_ips

logger = logging.getLogger(__name__)

NOISE_TAGS = ["script", "style", "noscript", "svg", "iframe", "form", "button"]


@dataclass
class PageData:
    url: str
    title: str | None = None
    meta_description: str | None = None
    headings: dict[str, list[str]] = field(default_factory=dict)
    text_lines: list[str] = field(default_factory=list)
    word_count: int = 0


@dataclass
class SiteContent:
    url: str
    final_url: str
    pages: list[PageData]
    digest: str
    truncated: bool


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


async def fetch_page(client: httpx.AsyncClient, url: str) -> tuple[str, str]:
    current = url
    for _ in range(5):
        host = urlsplit(current).hostname or ""
        check_hostname(host)
        await resolve_public_ips(host)
        try:
            resp = await client.get(current, follow_redirects=False)
        except httpx.TimeoutException:
            raise WebsiteFetchError("Timed out fetching the website.", status_code=504, code="WEBSITE_TIMEOUT")
        except httpx.HTTPError as exc:
            raise WebsiteFetchError(f"Could not connect: {exc.__class__.__name__}")

        if resp.is_redirect:
            location = resp.headers.get("location")
            if not location:
                raise WebsiteFetchError("Redirect without Location header.")
            current = normalize_url(urljoin(current, location))
            continue

        if resp.status_code in (401, 403):
            raise WebsiteFetchError(f"Website refused access (HTTP {resp.status_code}).",
                                    code="WEBSITE_ACCESS_DENIED")
        if resp.status_code == 404:
            raise WebsiteFetchError("Page not found (HTTP 404).", code="WEBSITE_NOT_FOUND")
        if resp.status_code >= 400:
            raise WebsiteFetchError(f"Website returned HTTP {resp.status_code}.")

        ctype = resp.headers.get("content-type", "").lower()
        if ctype and "html" not in ctype:
            raise WebsiteFetchError("URL does not point to an HTML page.", status_code=422,
                                    code="UNSUPPORTED_CONTENT_TYPE")
        return str(current), resp.text

    raise WebsiteFetchError("Too many redirects.")


def parse_page(url: str, html: str) -> PageData:
    soup = BeautifulSoup(html, "html.parser")
    page = PageData(url=url)

    if soup.title and soup.title.string:
        page.title = _clean(soup.title.string)

    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").lower()
        content = _clean(meta.get("content") or "")
        if name == "description" and content:
            page.meta_description = content

    for tag in soup(NOISE_TAGS):
        tag.decompose()
    for tag in soup.find_all(["nav", "header", "footer", "aside"]):
        tag.decompose()

    for level in ("h1", "h2", "h3"):
        vals = [_clean(h.get_text(" ")) for h in soup.find_all(level)]
        page.headings[level] = [v for v in dict.fromkeys(vals) if v][:15]

    root = soup.find("main") or soup.body or soup
    raw_lines = [_clean(line) for line in root.get_text("\n").split("\n")]
    seen = set()
    for line in raw_lines:
        if len(line) < 3 or line.lower() in seen:
            continue
        seen.add(line.lower())
        page.text_lines.append(line)
    page.word_count = sum(len(l.split()) for l in page.text_lines)
    return page


def build_digest(pages: list[PageData], max_chars: int) -> tuple[str, bool]:
    parts = []
    home = pages[0]
    parts.append(f"URL: {home.url}")
    if home.title:
        parts.append(f"TITLE: {home.title}")
    if home.meta_description:
        parts.append(f"META DESCRIPTION: {home.meta_description}")

    for page in pages:
        parts.append(f"\n--- PAGE: {page.url} ---")
        for level in ("h1", "h2", "h3"):
            if page.headings.get(level):
                parts.append(f"{level.upper()}: " + " | ".join(page.headings[level]))
        parts.append("CONTENT:\n" + "\n".join(page.text_lines))

    digest = "\n".join(parts)
    truncated = len(digest) > max_chars
    if truncated:
        digest = digest[:max_chars]
    return digest, truncated


async def extract_website(url: str) -> SiteContent:
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(settings.fetch_timeout, connect=8),
        follow_redirects=False,
        headers={"User-Agent": settings.user_agent, "Accept": "text/html"},
    )
    try:
        final_url, html = await fetch_page(client, url)
        home = parse_page(final_url, html)

        pages = [home]
        base_host = (urlsplit(final_url).hostname or "").lower()
        extra_links = []
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(final_url, a["href"].strip())
            parts = urlsplit(href)
            link_host = (parts.hostname or "").lower()
            path = parts.path.lower()
            if link_host == base_host and any(kw in path for kw in ["about", "service", "product"]):
                clean_url = f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}"
                if clean_url != final_url.rstrip("/") and clean_url not in extra_links:
                    extra_links.append(clean_url)
                    if len(extra_links) >= 2:
                        break

        for link in extra_links:
            try:
                sub_url, sub_html = await fetch_page(client, link)
                pages.append(parse_page(sub_url, sub_html))
            except Exception:
                pass
    finally:
        await client.aclose()

    total_words = sum(p.word_count for p in pages)
    if total_words < 10:
        from app.utils.errors import AppError
        raise AppError(422, "INSUFFICIENT_CONTENT",
                       "The website has too little text to analyse.")

    digest, truncated = build_digest(pages, settings.max_content_chars)
    return SiteContent(url=url, final_url=final_url, pages=pages,
                       digest=digest, truncated=truncated)
