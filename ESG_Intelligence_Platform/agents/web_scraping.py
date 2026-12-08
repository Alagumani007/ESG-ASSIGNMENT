"""Agent 5: reads public pages, honouring robots.txt, a rate limit and blocking private addresses."""
import ipaddress, socket, time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel
from agents.base import AgentSpec
from agents.web_search import HEADERS
from backend import database as db
from document_processing.text_chunker import chunk

class ScrapeOutput(BaseModel):
    scraped: list[str]
    skipped: list[str]

def check_public(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("only http/https URLs are allowed")
    for info in socket.getaddrinfo(parsed.hostname, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("private or local address blocked")

def allowed_by_robots(url: str) -> bool:
    check_public(url)
    response = requests.get(urljoin(url, "/robots.txt"), headers=HEADERS, timeout=10, allow_redirects=False)
    if response.status_code in (401, 403) or response.status_code >= 500:
        return False
    parser = RobotFileParser()
    parser.parse(response.text.splitlines() if response.status_code == 200 else [])
    return parser.can_fetch(HEADERS["User-Agent"], url)

def fetch(url: str) -> tuple[str, str, str | None]:
    """Return (title, text, next_page_url). Redirects are re-checked one hop at a time."""
    for _ in range(4):
        if not allowed_by_robots(url):
            raise PermissionError("blocked by robots.txt")
        response = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=False, stream=True)
        if response.is_redirect:
            url = urljoin(url, response.headers["Location"])
            continue
        response.raise_for_status()
        if "html" not in response.headers.get("Content-Type", ""):
            raise ValueError("not an HTML page (upload PDFs through Document Management)")
        body = response.raw.read(3_000_000, decode_content=True)
        soup = BeautifulSoup(body, "html.parser")
        following = soup.find("a", rel="next") or soup.find("link", rel="next")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        title = soup.title.get_text(strip=True) if soup.title else url
        text = soup.get_text("\n", strip=True)
        if len(text) < 200:
            raise ValueError("page has little static text (JavaScript-rendered pages are not supported)")
        return title, text[:20000], urljoin(url, following["href"]) if following and following.get("href") else None
    raise ValueError("too many redirects")

def store(url: str, title: str, text: str):
    """Web text becomes SECONDARY evidence: searchable, but never used for company metrics."""
    digest = f"web:{url}"
    existing = db.query("SELECT id FROM documents WHERE sha256=?", (digest,))
    doc_id = existing[0]["id"] if existing else db.insert(
        "documents", name=title[:120], sha256=digest, file_type="web", size_bytes=len(text), path=url,
        company="", source_type="secondary", status="extracted", error="", warnings=[], uploaded_at=db.now())
    db.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
    for index, piece in enumerate(chunk(text)[:30], start=1):
        db.insert("chunks", doc_id=doc_id, location=f"web passage {index}", text=piece, year=None, facility=None, category="")
    db.execute("INSERT OR REPLACE INTO web_sources(url,title,provider,status,retrieved_at,content) VALUES(?,?,?,?,?,?)",
               (url, title, "scraper", "ok", db.now(), text[:2000]))

def run(ctx: dict) -> ScrapeOutput:
    urls = list(ctx.get("urls", [])) + [r["url"] for r in ctx.get("results", [])]
    scraped, skipped, queue, pages = [], [], [(u, 0) for u in dict.fromkeys(urls)], 0
    while queue and pages < 6:
        url, depth = queue.pop(0)
        try:
            title, text, following = fetch(url)
            store(url, title, text)
            scraped.append(url)
            if following and depth < 2:                  # follow pagination, at most two extra pages
                queue.insert(0, (following, depth + 1))
        except Exception as error:
            skipped.append(f"{url}: {type(error).__name__}: {str(error)[:100]}")
        pages += 1
        time.sleep(1)                                    # rate limit
    return ScrapeOutput(scraped=scraped, skipped=skipped)

AGENT = AgentSpec("Web Scraping", "Reads public web pages while respecting robots.txt and rate limits.",
                  ["requests", "BeautifulSoup", "robotparser"], [], ScrapeOutput, run, order=5)
