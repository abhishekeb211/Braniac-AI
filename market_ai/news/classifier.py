import logging
import re
from typing import Dict, Any, Optional

logger = logging.getLogger("news_classifier")

class NewsClassifier:
    """
    Classifies news events into categories (sentiment, event_type).
    Uses rule-based logic as a fast fallback and LLM for deeper analysis if available.
    """

    def __init__(self, use_llm: bool = False, model_name: str = "llama3"):
        self.use_llm = use_llm
        self.model_name = model_name
        self._llm_available = False
        
        if use_llm:
            try:
                import ollama
                self._llm_available = True
            except ImportError:
                logger.warning("Ollama library not found. Falling back to rule-based classification.")

    def classify(self, headline: str) -> Dict[str, Any]:
        """
        Classifies a news headline.
        """
        # 1. Fast Rule-Based Fallback
        result = self._rule_based_classify(headline)
        
        # 2. Refine with LLM if requested and available
        if self.use_llm and self._llm_available:
            llm_result = self._llm_classify(headline)
            if llm_result:
                result.update(llm_result)
        
        return result

    def _rule_based_classify(self, headline: str) -> Dict[str, Any]:
        h = headline.lower()
        
        # Sentiment detection
        sentiment = "neutral"
        pos_words = r"\b(profit|surge|growth|jump|rally|upgrade|beat|positive|bullish|dividend|acquisition)\b"
        neg_words = r"\b(loss|plunge|drop|fall|slump|downgrade|miss|negative|bearish|fraud|lawsuit|investigation)\b"
        
        if re.search(pos_words, h):
            sentiment = "positive"
        elif re.search(neg_words, h):
            sentiment = "negative"

        # Event type detection
        event_type = "other"
        types = {
            "earnings": r"\b(earnings|quarterly|q1|q2|q3|q4|profit|loss|results)\b",
            "corporate": r"\b(acquisition|merger|m&a|buyout|spinoff|ipo|ceo|cfo|management)\b",
            "regulatory": r"\b(sec|lawsuit|investigation|fine|penalty|compliance|legal)\b",
            "macro": r"\b(fed|inflation|interest rate|cpi|gdp|unemployment)\b",
            "dividend": r"\b(dividend|split|bonus|rights)\b"
        }
        
        for etype, pattern in types.items():
            if re.search(pattern, h):
                event_type = etype
                break
                
        # 1. Determine Market Impact Level (High / Medium / Low)
        impact_level = "low"
        if event_type in ("macro", "regulatory"):
            impact_level = "high"
        elif event_type in ("earnings", "corporate", "dividend") or sentiment != "neutral":
            impact_level = "medium"
            
        # 2. Extract Specific Risk and Catalysts Tags
        risk_tags = []
        if "rate" in h or "fed" in h or "inflation" in h:
            risk_tags.append("monetary_policy")
        if "lawsuit" in h or "investigation" in h or "sec" in h or "fine" in h:
            risk_tags.append("regulatory_threat")
        if "earnings" in h or "profit" in h or "loss" in h:
            risk_tags.append("financial_performance")
        if "acquisition" in h or "merger" in h:
            risk_tags.append("m&a_catalyst")
            
        if not risk_tags:
            risk_tags.append("general_news")

        return {
            "sentiment": sentiment,
            "event_type": event_type,
            "confidence": 0.6 if sentiment != "neutral" else 0.4,
            "impact_level": impact_level,
            "risk_tags": risk_tags
        }

    def _llm_classify(self, headline: str) -> Optional[Dict[str, Any]]:
        """Uses Ollama to classify sentiment, event type, market impact, and risk tags."""
        try:
            import ollama
            prompt = (
                f"Classify the following financial headline into sentiment (positive, negative, neutral), "
                f"event_type (earnings, corporate, regulatory, macro, dividend, other), "
                f"impact_level (high, medium, low), and risk_tags (e.g. ['monetary_policy', 'regulatory_threat', 'financial_performance', 'general_news']). "
                f"Return ONLY a JSON object like: "
                f"{{\"sentiment\": \"...\", \"event_type\": \"...\", \"confidence\": 0.8, \"impact_level\": \"...\", \"risk_tags\": [...]}}\n\n"
                f"Headline: {headline}"
            )
            
            response = ollama.chat(model=self.model_name, messages=[
                {'role': 'user', 'content': prompt}
            ])
            
            content = response['message']['content']
            # Basic JSON extraction
            import json
            match = re.search(r"\{.*\}", content.replace("\n", ""), re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception as exc:
            logger.error(f"LLM classification failed: {exc}")
        return None

