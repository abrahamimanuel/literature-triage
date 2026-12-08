"""The real arXiv API client."""

import re
import time
import xml.etree.ElementTree as ElementTree
from datetime import datetime

import httpx

from src.domain import ArxivGateway, ArxivPaper, ArxivUnavailableError

_SEARCH_URL = "https://export.arxiv.org/api/query"
_ATOM = "http://www.w3.org/2005/Atom"
_ARXIV = "http://arxiv.org/schemas/atom"
_VERSION_RE = re.compile(r"^(.*)v(\d+)$")
_TIMEOUT = 30.0


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _parse_datetime(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _entry_text(entry: ElementTree.Element, tag: str) -> str:
    node = entry.find(f"{{{_ATOM}}}{tag}")
    if node is None or node.text is None:
        return ""
    return node.text


def _reach_error(error: httpx.HTTPError) -> ArxivUnavailableError:
    if isinstance(error, httpx.TimeoutException):
        return ArxivUnavailableError("Could not reach arXiv: the request timed out. Try again in a minute.")
    if isinstance(error, httpx.HTTPStatusError):
        return ArxivUnavailableError(
            f"Could not reach arXiv (HTTP {error.response.status_code}). "
            "Check your connection and try again in a minute."
        )
    return ArxivUnavailableError("Could not reach arXiv. Check your connection and try again in a minute.")


class ArxivHttpGateway(ArxivGateway):
    """The arXiv API client the engine uses in production. Implements UC-02 and UC-07."""

    def __init__(self, min_interval_seconds: float = 3.0) -> None:
        self._min_interval_seconds = min_interval_seconds
        self._last_request = 0.0

    def search(self, query: str, max_results: int) -> list[ArxivPaper]:
        """Return the most recent papers matching a query. Implements UC-02."""
        search_query = " AND ".join(f"all:{word}" for word in query.split())
        params = {
            "search_query": search_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        self._wait()
        try:
            response = httpx.get(_SEARCH_URL, params=params, follow_redirects=True, timeout=_TIMEOUT)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise _reach_error(error) from error
        try:
            root = ElementTree.fromstring(response.text)
            entries = root.findall(f"{{{_ATOM}}}entry")
            return [self._parse_entry(entry) for entry in entries]
        except (ElementTree.ParseError, ValueError, KeyError, IndexError, AttributeError):
            raise ArxivUnavailableError("arXiv sent a reply this app could not read. Try again, or use simpler search words.")

    def download_pdf(self, paper: ArxivPaper) -> bytes:
        """Return the PDF bytes of a paper. Implements UC-07."""
        self._wait()
        try:
            response = httpx.get(paper.pdf_url, follow_redirects=True, timeout=_TIMEOUT)
        except httpx.HTTPError as error:
            raise _reach_error(error) from error
        if response.status_code == 404:
            raise ArxivUnavailableError(f"arXiv has no PDF for '{paper.arxiv_id}'. The paper may have been withdrawn.")
        try:
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise _reach_error(error) from error
        if not response.content.startswith(b"%PDF"):
            raise ArxivUnavailableError(f"arXiv did not return a PDF for '{paper.arxiv_id}'. Try again later, or open the paper's page on arxiv.org.")
        return response.content

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._min_interval_seconds:
            time.sleep(self._min_interval_seconds - elapsed)
        self._last_request = time.monotonic()

    def _parse_entry(self, entry: ElementTree.Element) -> ArxivPaper:
        entry_id = _entry_text(entry, "id")
        raw_id = entry_id.split("/abs/", 1)[1] if "/abs/" in entry_id else entry_id.rsplit("/", 1)[-1]
        match = _VERSION_RE.match(raw_id)
        if match is None:
            raise ValueError(f"unrecognised arXiv id '{raw_id}'")
        arxiv_id = match.group(1)
        version = int(match.group(2))

        authors = []
        for author in entry.findall(f"{{{_ATOM}}}author"):
            name = author.find(f"{{{_ATOM}}}name")
            if name is not None and name.text:
                authors.append(name.text.strip())

        primary_category = ""
        primary = entry.find(f"{{{_ARXIV}}}primary_category")
        if primary is not None:
            primary_category = primary.attrib.get("term", "")

        pdf_url = ""
        for link in entry.findall(f"{{{_ATOM}}}link"):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "")
        if not pdf_url:
            raise ValueError("entry has no pdf link")

        published_text = _entry_text(entry, "published")

        return ArxivPaper(
            arxiv_id=arxiv_id,
            version=version,
            title=_collapse(_entry_text(entry, "title")),
            authors=authors,
            abstract=_collapse(_entry_text(entry, "summary")),
            primary_category=primary_category,
            published=_parse_datetime(published_text) if published_text else None,
            updated=_parse_datetime(_entry_text(entry, "updated")),
            abs_url=f"https://arxiv.org/abs/{arxiv_id}",
            pdf_url=pdf_url,
        )
