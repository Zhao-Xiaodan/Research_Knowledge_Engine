"""Content fetching: YouTube transcripts, papers, and generic web pages."""

import re

import requests
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi


def extract_video_id(url: str) -> str | None:
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r"(?:v=|/v/|youtu\.be/)([a-zA-Z0-9_-]{11})",
        r"(?:embed/)([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def fetch_youtube(url: str) -> str:
    """Fetch YouTube transcript text."""
    video_id = extract_video_id(url)
    if not video_id:
        raise ValueError(f"Could not extract video ID from: {url}")

    ytt_api = YouTubeTranscriptApi()
    transcript = ytt_api.fetch(video_id)
    text = " ".join(snippet.text for snippet in transcript)
    return text


def fetch_paper(url: str) -> str:
    """Fetch paper content via Semantic Scholar API or fallback to web scraping.

    Supports arXiv URLs, DOIs, and Semantic Scholar IDs.
    """
    # Try Semantic Scholar API first
    paper_id = _extract_paper_id(url)
    if paper_id:
        try:
            resp = requests.get(
                f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}",
                params={"fields": "title,abstract,tldr"},
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                parts = []
                if data.get("title"):
                    parts.append(f"Title: {data['title']}")
                if data.get("abstract"):
                    parts.append(f"Abstract: {data['abstract']}")
                if data.get("tldr") and data["tldr"].get("text"):
                    parts.append(f"TL;DR: {data['tldr']['text']}")
                if parts:
                    return "\n\n".join(parts)
        except requests.RequestException:
            pass

    # Fallback to web scraping
    return fetch_generic(url)


def _extract_paper_id(url: str) -> str | None:
    """Extract a Semantic Scholar-compatible paper ID from URL."""
    # arXiv
    arxiv_match = re.search(r"arxiv\.org/(?:abs|pdf)/(\d+\.\d+)", url)
    if arxiv_match:
        return f"ArXiv:{arxiv_match.group(1)}"

    # DOI
    doi_match = re.search(r"doi\.org/(10\.\d+/[^\s]+)", url)
    if doi_match:
        return f"DOI:{doi_match.group(1)}"

    return None


def fetch_generic(url: str) -> str:
    """Fetch and extract main text content from a web page."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Research Knowledge Engine)"
    }
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove scripts, styles, nav elements
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    # Try to find main content
    main = soup.find("main") or soup.find("article") or soup.find("body")
    if not main:
        return soup.get_text(separator="\n", strip=True)[:10000]

    text = main.get_text(separator="\n", strip=True)
    # Limit content length to avoid excessive LLM costs
    return text[:10000]


def fetch_content(url: str, source_type: str = "Other") -> str:
    """Route to appropriate fetcher based on source type."""
    source_type = (source_type or "Other").lower()

    if source_type == "youtube" or "youtube.com" in url or "youtu.be" in url:
        return fetch_youtube(url)
    elif source_type == "paper" or "arxiv.org" in url or "doi.org" in url:
        return fetch_paper(url)
    else:
        return fetch_generic(url)
