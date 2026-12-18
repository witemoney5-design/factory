"""Sources that need API access. Not scraped, not simulated: they report 'unavailable'."""
from __future__ import annotations

NAME_REDDIT = "reddit"
NAME_TRENDS = "google_trends"


def reddit(query: str = "", limit: int = 0) -> dict:
    """Reddit is a lead source only, and only through its official API with owner-provided credentials."""
    return {"status": "unavailable", "reason": "unavailable: needs API access (Reddit API credentials from the owner)", "items": []}


def google_trends(query: str = "", limit: int = 0) -> dict:
    """Google Trends has no official public API for this use; no scraping."""
    return {"status": "unavailable", "reason": "unavailable: needs API access (no official Google Trends API access configured)", "items": []}
