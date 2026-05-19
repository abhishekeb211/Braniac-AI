import logging
import hashlib
import feedparser
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import time

from market_ai.security.ssrf import secure_fetch_rss

logger = logging.getLogger("news_processor")

class NewsProcessor:
    """
    Processes RSS feeds and extracts news metadata while ensuring fair use.
    Implements deduplication via content fingerprinting.
    """

    def __init__(self, fingerprint_history_size: int = 1000):
        # In production, this would be a cache or DB check.
        self._fingerprints: set[str] = set()
        self._max_history = fingerprint_history_size

    def _generate_fingerprint(self, headline: str, url: str) -> str:
        """MD5 fingerprint to identify duplicate stories."""
        content = f"{headline.strip().lower()}|{url.strip().lower()}"
        return hashlib.md5(content.encode("utf-8")).hexdigest()

    def process_feed(self, url: str, asset_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Fetches and processes a single RSS feed.
        """
        raw_xml = secure_fetch_rss(url)
        if not raw_xml:
            return []

        feed = feedparser.parse(raw_xml)
        processed_events = []

        for entry in feed.entries:
            headline = entry.get("title", "")
            source_url = entry.get("link", "")
            
            if not headline or not source_url:
                continue

            # Deduplication
            fp = self._generate_fingerprint(headline, source_url)
            if fp in self._fingerprints:
                continue
            
            # Maintain a small in-memory history to avoid recent duplicates
            if len(self._fingerprints) >= self._max_history:
                self._fingerprints.clear() # Reset if too large (simplified)
            self._fingerprints.add(fp)

            # Date Parsing
            dt = None
            if "published_parsed" in entry:
                dt = datetime.fromtimestamp(time.mktime(entry.published_parsed), tz=timezone.utc)
            elif "updated_parsed" in entry:
                dt = datetime.fromtimestamp(time.mktime(entry.updated_parsed), tz=timezone.utc)
            else:
                dt = datetime.now(timezone.utc)

            processed_events.append({
                "asset_id": asset_id,
                "headline": headline,
                "source_url": source_url,
                "published_at": dt,
                "fingerprint": fp
            })

        logger.info(f"Processed {len(processed_events)} new news events from {url}")
        return processed_events
