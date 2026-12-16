#!/usr/bin/env python3
"""Safe, citation-oriented web search utilities for Codette."""

from __future__ import annotations

import html
import logging
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from ipaddress import ip_address
from typing import List, Optional


logger = logging.getLogger(__name__)

USER_AGENT = "CodetteWebResearch/1.0 (+safe text retrieval)"
DEFAULT_TIMEOUT = 8
MAX_HTML_BYTES = 350_000
MAX_TEXT_CHARS = 2200
DUCKDUCKGO_HTML = "https://html.duckduckgo.com/html/"
EXPLICIT_WEB_RESEARCH_PATTERNS = [
    re.compile(r"\bsearch (?:the )?web\b", re.I),
    re.compile(r"\bsearch online\b", re.I),
    re.compile(r"\bweb search\b", re.I),
    re.compile(r"\bonline search\b", re.I),
    re.compile(r"\blook (?:this|that|it) up online\b", re.I),
    re.compile(r"\blook (?:this|that|it) up on the web\b", re.I),
    re.compile(r"\blook up online\b", re.I),
    re.compile(r"\bcheck (?:the )?web\b", re.I),
    re.compile(r"\bcheck online\b", re.I),
    re.compile(r"\bbrowse the web\b", re.I),
    re.compile(r"\bfind (?:this|that|it) online\b", re.I),
    # 2026-08-03: the patterns above only recognise a narrow set of phrasings,
    # and missing an explicit request is not a neutral failure — she answers
    # from memory instead of looking, which is a hallucination path.
    #
    # "find online resources about X" was missed because the rule demanded
    # find + this/that/it + online. Allow a short object between the two words,
    # in either order ("find online resources", "find resources online").
    re.compile(r"\bfind\b[^.?!]{0,40}\bonline\b", re.I),
    # Bare "look up X" is an explicit instruction to go and look, whether or
    # not the user says "online". Anchored to the verb phrase so that
    # "the lookup table" and "I looked up to him" do not match.
    re.compile(r"\blook up\b(?! to\b)", re.I),
    re.compile(r"\bgoogle\b(?! (?:docs|drive|sheets|scholar)\b)", re.I),
    # 2026-12-16, Jonathan: "use the phrase use web explicitly". Not followed by
    # a word that makes it a software term ("use web sockets", "use the web
    # API", "use web components").
    re.compile(
        r"\buse (?:the )?web\b(?!\s*(?:sockets?|apis?|apps?|servers?|pages?|browsers?|"
        r"frameworks?|components?|workers?|fonts?|views?|hooks?|assembly|dev|design)\b)",
        re.I,
    ),
]
CURRENT_FACT_HINT_PATTERNS = [
    re.compile(r"\blatest\b", re.I),
    re.compile(r"\bcurrent\b", re.I),
    re.compile(r"\brecent\b", re.I),
    re.compile(r"\btoday('?s)?\b", re.I),
    re.compile(r"\bnews\b", re.I),
    re.compile(r"\brelease notes?\b", re.I),
    re.compile(r"\bversion\b", re.I),
    re.compile(r"\bupdate(?:d|s)?\b", re.I),
    re.compile(r"\bdocs?\b", re.I),
    re.compile(r"\bdocumentation\b", re.I),
    re.compile(r"\bprice\b", re.I),
    re.compile(r"\bavailability\b", re.I),
    re.compile(r"\bstatus\b", re.I),
    # 2026-08-03: recency expressed as a time window rather than the word
    # "latest". "What happened in AI research this week?" is unmistakably a
    # request for current fact and matched nothing here.
    re.compile(r"\bthis (?:week|month|year|morning)\b", re.I),
    re.compile(r"\b(?:last|past) (?:week|month|year|few (?:days|weeks|months))\b", re.I),
    re.compile(r"\bwhat(?:'s| is| has| have)? happen(?:ed|ing|s)?\b", re.I),
    re.compile(r"\bright now\b", re.I),
    re.compile(r"\bas of\b", re.I),
    re.compile(r"\bnowadays\b", re.I),
    re.compile(r"\b20\d{2}\b", re.I),   # an explicit recent year
]
NON_FACTUAL_CONVERSATION_PATTERNS = [
    re.compile(r"\bhow do you like\b", re.I),
    re.compile(r"\bwhat would you like\b", re.I),
    re.compile(r"\bgive me (?:a )?detailed way you would like\b", re.I),
    re.compile(r"\btell me your approach\b", re.I),
    re.compile(r"\bwhat was that\b", re.I),
    re.compile(r"\beverything ok\b", re.I),
]


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str = ""
    source: str = "duckduckgo"
    fetched_text: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "fetched_text": self.fetched_text,
        }


class _SearchResultsParser(HTMLParser):
    """Extract result anchors from DuckDuckGo HTML results."""

    def __init__(self):
        super().__init__()
        self.results: List[SearchResult] = []
        self._capture_anchor = False
        self._current_href = ""
        self._current_text: List[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            href = attrs.get("href", "")
            cls = attrs.get("class", "")
            if "result__a" in cls or "result-link" in cls:
                self._capture_anchor = True
                self._current_href = href
                self._current_text = []

    def handle_data(self, data):
        if self._capture_anchor:
            self._current_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._capture_anchor:
            title = " ".join(part.strip() for part in self._current_text if part.strip()).strip()
            url = _normalize_result_url(self._current_href)
            if title and url:
                self.results.append(SearchResult(title=title, url=url))
            self._capture_anchor = False
            self._current_href = ""
            self._current_text = []


class _TextExtractor(HTMLParser):
    """Very small HTML to visible-text extractor."""

    def __init__(self):
        super().__init__()
        self.parts: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
        elif tag in {"p", "div", "section", "article", "main", "li", "h1", "h2", "h3", "h4", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag in {"p", "div", "section", "article", "main", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth:
            return
        text = data.strip()
        if text:
            self.parts.append(text + " ")

    def get_text(self) -> str:
        text = "".join(self.parts)
        text = html.unescape(text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        return text.strip()


def _normalize_result_url(url: str) -> str:
    if not url:
        return ""
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("/l/?uddg="):
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        resolved = qs.get("uddg", [""])[0]
        return urllib.parse.unquote(resolved)
    return url


def _is_safe_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return False
        hostname = parsed.hostname
        if not hostname:
            return False
        if hostname in {"localhost", "127.0.0.1", "::1"}:
            return False

        try:
            ip = ip_address(hostname)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        except ValueError:
            pass

        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                addr = info[4][0]
                ip = ip_address(addr)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    return False
        except socket.gaierror:
            return False
        return True
    except Exception:
        return False


def _fetch_bytes(url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(MAX_HTML_BYTES)


def search_web(query: str, max_results: int = 3) -> List[SearchResult]:
    """Search the public web using a text-only endpoint and return safe results."""
    if not query.strip():
        return []
    payload = urllib.parse.urlencode({"q": query}).encode("utf-8")
    req = urllib.request.Request(
        DUCKDUCKGO_HTML,
        data=payload,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT) as resp:
            raw = resp.read(MAX_HTML_BYTES).decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as e:
        logger.warning("Web search failed: %s", e)
        return []

    parser = _SearchResultsParser()
    parser.feed(raw)
    safe_results = []
    for result in parser.results:
        if _is_safe_url(result.url):
            safe_results.append(result)
        if len(safe_results) >= max_results:
            break
    return safe_results


def fetch_url_text(url: str, max_chars: int = MAX_TEXT_CHARS) -> str:
    """Fetch a page and return visible text, capped and stripped."""
    if not _is_safe_url(url):
        return ""
    try:
        raw = _fetch_bytes(url).decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return ""

    extractor = _TextExtractor()
    extractor.feed(raw)
    text = extractor.get_text()
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0] + "..."
    return text


def research_query(query: str, max_results: int = 3) -> List[SearchResult]:
    """Search and fetch text for top safe results."""
    results = search_web(query, max_results=max_results)
    for result in results:
        result.fetched_text = fetch_url_text(result.url)
        if result.fetched_text and not result.snippet:
            result.snippet = result.fetched_text[:240].replace("\n", " ")
    return results


def query_requests_web_research(query: str) -> bool:
    """Return True when the user explicitly asks for a live web lookup."""
    text = (query or "").strip()
    if not text:
        return False
    return any(pattern.search(text) for pattern in EXPLICIT_WEB_RESEARCH_PATTERNS)


def query_benefits_from_web_research(query: str) -> bool:
    """Return True when a query looks like it needs current facts, not just permission."""
    text = (query or "").strip()
    if not text:
        return False
    if any(pattern.search(text) for pattern in NON_FACTUAL_CONVERSATION_PATTERNS):
        return False
    return any(pattern.search(text) for pattern in CURRENT_FACT_HINT_PATTERNS)
