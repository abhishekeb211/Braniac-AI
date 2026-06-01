"""
FinBERT headline sentiment analyser.

Model  : ProsusAI/finbert  (HuggingFace Transformers)
Source : RSS feeds — Yahoo Finance, Economic Times (India), CoinDesk (crypto)

Lazy import: torch / transformers are only loaded on first call so the base
Docker image stays lightweight. Install via requirements-dl.txt.

Usage
-----
    analyser = FinBertAnalyser()
    result = analyser.analyse(["Apple beats earnings estimates", "Market sell-off"])
    # {"sentiment": "positive", "positive": 0.72, "negative": 0.14,
    #  "neutral": 0.14, "headlines_analysed": 2}
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class ModelUnavailableError(Exception):
    """
    Raised when a sentiment model (FinBERT) is not available.

    Callers should catch this to degrade gracefully rather than surfacing
    an opaque empty / neutral result.

    Attributes
    ----------
    reason:
        Human-readable explanation (e.g. "transformers not installed").
    data_available:
        Always ``False`` — signals that no model output is available.
    """

    data_available: bool = False

    def __init__(self, reason: str = "FinBERT model unavailable") -> None:
        super().__init__(reason)
        self.reason = reason

# RSS headline sources per asset-type keyword
RSS_SOURCES: dict[str, list[str]] = {
    "us":          ["https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"],
    "equity_us":   ["https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"],
    "india":       ["https://economictimes.indiatimes.com/markets/rss.cms"],
    "equity_india":["https://economictimes.indiatimes.com/markets/rss.cms"],
    "crypto":      ["https://www.coindesk.com/arc/outboundfeeds/rss/"],
    "index":       ["https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"],
}

_MODEL_NAME = "ProsusAI/finbert"


class FinBertAnalyser:
    """FinBERT-based sentiment scorer for financial headlines."""

    def __init__(self) -> None:
        self._pipeline = None   # lazy-loaded on first call

    def _load(self) -> None:
        if self._pipeline is not None:
            return
        try:
            from transformers import pipeline as hf_pipeline  # type: ignore
            self._pipeline = hf_pipeline(
                "text-classification",
                model=_MODEL_NAME,
                tokenizer=_MODEL_NAME,
                return_all_scores=True,
                device=-1,   # CPU; set to 0 for GPU
            )
            logger.info("FinBERT pipeline loaded from %s", _MODEL_NAME)
        except ImportError:
            logger.warning(
                "transformers not installed — FinBERT unavailable. "
                "Install with: pip install transformers torch (see requirements-dl.txt)"
            )
            self._pipeline = "unavailable"

    def analyse(self, headlines: list[str]) -> dict:
        """
        Score a list of headlines.

        Returns
        -------
        dict with keys: sentiment, positive, negative, neutral, headlines_analysed,
        model, data_available

        Raises
        ------
        ModelUnavailableError
            When the FinBERT pipeline could not be loaded (transformers not
            installed). Callers should catch this to degrade gracefully.
        """
        if not headlines:
            return _neutral_result(0, None)

        self._load()
        if self._pipeline == "unavailable":
            raise ModelUnavailableError(
                "FinBERT unavailable: transformers/torch not installed. "
                "Install requirements-dl.txt or catch ModelUnavailableError to degrade gracefully."
            )

        # Allow passing list of dicts (with metadata) or strings
        texts = [h.get("title", "") if isinstance(h, dict) else h for h in headlines]
        
        totals = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
        valid = 0
        individual_results = []
        
        for i, text in enumerate(texts):
            if not text or not text.strip():
                continue
            try:
                # pipeline returns [[{label, score}, ...]]
                scores = self._pipeline(text[:512], truncation=True)[0]
                dominant_score = 0.0
                dominant_label = "neutral"
                
                for item in scores:
                    label = item["label"].lower()
                    if label in totals:
                        totals[label] += item["score"]
                    if item["score"] > dominant_score:
                        dominant_score = item["score"]
                        dominant_label = label
                        
                # Classification logic
                event_type = self._classify_event(text)
                
                meta = headlines[i] if isinstance(headlines[i], dict) else {"title": text}
                source_tier = self._classify_source_tier(meta.get("link", ""))
                
                individual_results.append({
                    "headline": text,
                    "url": meta.get("link", ""),
                    "published_at": meta.get("published_at", None),
                    "sentiment": dominant_label,
                    "event_type": event_type,
                    "source_tier": source_tier
                })
                
                valid += 1
            except Exception as exc:
                logger.debug("FinBERT inference error: %s", exc)

        if valid == 0:
            return _neutral_result(len(headlines), None)

        avg = {k: round(v / valid, 4) for k, v in totals.items()}
        dominant = max(avg, key=lambda k: avg[k])
        
        # Enrich each result with impact factor and highlighted HTML
        for result in individual_results:
            result["impact_factor"] = self._compute_impact_factor(
                result["sentiment"], avg.get(result["sentiment"], 0.5),
                result.get("event_type", "other"),
                result.get("source_tier", 3) if "source_tier" not in result else self._classify_source_tier(result.get("url", "")),
            )
            highlighted, keywords = self._highlight_keywords(result["headline"])
            result["highlighted_html"] = highlighted
            result["impact_keywords"] = keywords
        
        return {
            "sentiment": dominant,
            "positive": avg["positive"],
            "negative": avg["negative"],
            "neutral":  avg["neutral"],
            "headlines_analysed": valid,
            "model": _MODEL_NAME,
            "data_available": True,
            "articles": individual_results
        }
        
    def _classify_event(self, text: str) -> str:
        text = text.lower()
        if any(w in text for w in ["earnings", "eps", "revenue", "profit", "q1", "q2", "q3", "q4"]): return "earnings"
        if any(w in text for w in ["dividend", "yield", "payout"]): return "dividend"
        if any(w in text for w in ["merger", "acquisition", "acquire", "buyout", "m&a"]): return "m&a"
        if any(w in text for w in ["regulatory", "sec", "lawsuit", "sued", "probe", "investigation"]): return "regulatory"
        if any(w in text for w in ["split", "bonus", "buyback"]): return "corporate_action"
        if any(w in text for w in ["ceo", "cfo", "resigns", "steps down", "appointed"]): return "management"
        if any(w in text for w in ["inflation", "fed", "rate", "cpi", "gdp", "recession"]): return "macro"
        return "other"
        
    def _classify_source_tier(self, url: str) -> int:
        url = url.lower()
        if "sec.gov" in url or "bseindia" in url or "nseindia" in url or "investor" in url: return 1
        if "yahoo.com" in url or "bloomberg" in url or "reuters" in url or "wsj" in url: return 2
        if "economictimes" in url or "moneycontrol" in url or "cnbc" in url: return 2
        if "coindesk" in url or "cointelegraph" in url: return 2
        if "twitter.com" in url or "reddit.com" in url or "stocktwits" in url: return 4
        return 3

    # ── Impact scoring ────────────────────────────────────────────────────

    _EVENT_SEVERITY = {
        "earnings": 9, "m&a": 9, "regulatory": 8, "management": 7,
        "dividend": 6, "corporate_action": 6, "macro": 8, "other": 3,
    }

    _IMPACT_KEYWORDS = {
        # (word/phrase, category, weight)
        "earnings":    ("positive", 8), "revenue":     ("positive", 7),
        "profit":      ("positive", 7), "beat":        ("positive", 8),
        "guidance":    ("neutral",  6), "miss":        ("negative", 8),
        "downgrade":   ("negative", 8), "upgrade":     ("positive", 8),
        "dividend":    ("positive", 6), "buyback":     ("positive", 6),
        "acquisition": ("neutral",  7), "merger":      ("neutral",  7),
        "lawsuit":     ("negative", 7), "probe":       ("negative", 7),
        "investigation":("negative", 7), "sec":        ("negative", 6),
        "ceo":         ("neutral",  6), "resigns":     ("negative", 7),
        "appointed":   ("positive", 5), "split":       ("positive", 5),
        "inflation":   ("macro",    8), "fed":         ("macro",    9),
        "rate cut":    ("macro",    9), "rate hike":   ("macro",    9),
        "recession":   ("macro",    9), "gdp":         ("macro",    7),
        "cpi":         ("macro",    8), "sell-off":     ("negative", 8),
        "rally":       ("positive", 7), "crash":       ("negative", 9),
        "surge":       ("positive", 7), "plunge":      ("negative", 8),
        "all-time high":("positive", 8), "record":     ("positive", 6),
        "bankruptcy":  ("negative", 10),"default":     ("negative", 9),
    }

    def _compute_impact_factor(self, sentiment: str, sentiment_score: float,
                                event_type: str, source_tier: int) -> int:
        """Compute 1-10 impact factor based on event severity × sentiment × source."""
        severity = self._EVENT_SEVERITY.get(event_type, 3)
        magnitude = abs(sentiment_score - 0.33) * 3  # 0-2 range
        tier_boost = max(0, (5 - source_tier)) * 0.5  # tier 1=2.0, tier 4=0.5
        raw = severity * 0.5 + magnitude * 2.0 + tier_boost
        return max(1, min(10, round(raw)))

    def _highlight_keywords(self, text: str) -> tuple[str, list[dict]]:
        """Return (highlighted_html, keywords_list) with impact words span-wrapped."""
        import re
        keywords_found = []
        highlighted = text
        
        # Sort by length descending to avoid partial matches
        sorted_kws = sorted(self._IMPACT_KEYWORDS.keys(), key=len, reverse=True)
        for kw in sorted_kws:
            category, weight = self._IMPACT_KEYWORDS[kw]
            pattern = re.compile(re.escape(kw), re.IGNORECASE)
            if pattern.search(highlighted):
                keywords_found.append({"word": kw, "category": category, "weight": weight})
                replacement = (
                    f'<span class="impact-word {category}" title="{category.upper()} impact (weight: {weight})"'
                    f' data-category="{category}" data-weight="{weight}">'
                    f'{kw.upper()}</span>'
                )
                highlighted = pattern.sub(replacement, highlighted, count=1)
        
        return highlighted, keywords_found

    async def analyse_for_asset(self, ticker: str, asset_type: str = "us") -> dict:
        """
        Fetch RSS headlines for a ticker and return sentiment scores.

        Runs the blocking RSS fetch in a thread pool so it is safe to await
        from async FastAPI endpoints and Celery tasks.

        Parameters
        ----------
        ticker     : e.g. "AAPL", "RELIANCE", "BTC"
        asset_type : "us" | "india" | "crypto"
        """
        headlines = await asyncio.to_thread(self._fetch_headlines, ticker, asset_type)
        result = self.analyse(headlines)
        result["ticker"] = ticker
        return result

    @staticmethod
    def _fetch_headlines(ticker: str, asset_type: str) -> list[dict]:
        """Fetch headlines from RSS securely — returns empty list on any error."""
        try:
            import feedparser  # type: ignore
            import time
            from datetime import datetime, timezone
            from market_ai.security.ssrf import secure_fetch_rss
        except ImportError:
            logger.warning("feedparser not installed — skipping RSS fetch. pip install feedparser")
            return []

        templates = RSS_SOURCES.get(asset_type, RSS_SOURCES["us"])
        headlines: list[dict] = []
        for tmpl in templates:
            url = tmpl.format(ticker=ticker)
            try:
                # Use secure fetch to guard against SSRF
                xml_content = secure_fetch_rss(url)
                if not xml_content:
                    continue
                
                # feedparser.parse can parse raw XML string content!
                feed = feedparser.parse(xml_content)
                for entry in feed.entries[:20]:
                    title = getattr(entry, "title", "")
                    link = getattr(entry, "link", "")
                    
                    published_at = None
                    if hasattr(entry, "published_parsed") and entry.published_parsed:
                        published_at = datetime.fromtimestamp(time.mktime(entry.published_parsed), tz=timezone.utc)
                    
                    if title:
                        headlines.append({
                            "title": title,
                            "link": link,
                            "published_at": published_at
                        })
            except Exception as exc:
                logger.debug("RSS fetch error for %s: %s", url, exc)
        return headlines


def _neutral_result(n: int, individual_results: list = None) -> dict:
    return {
        "sentiment": "neutral",
        "positive": 0.0,
        "negative": 0.0,
        "neutral": 1.0,
        "headlines_analysed": n,
        "model": "stub",
        "data_available": False,
        "articles": individual_results or []
    }


# Module-level singleton
_analyser: Optional[FinBertAnalyser] = None


def get_analyser() -> FinBertAnalyser:
    global _analyser
    if _analyser is None:
        _analyser = FinBertAnalyser()
    return _analyser
