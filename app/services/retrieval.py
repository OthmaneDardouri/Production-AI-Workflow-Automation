import logging
from typing import Dict, Any
from app.models import RetrievalResult, ClassificationResult

logger = logging.getLogger(__name__)


class RetrieverService:
    """Service for retrieving data from mixed sources."""

    def retrieve(
        self,
        query: str,
        sources: list = None,
        limit: int = 10,
    ) -> list:
        """Retrieve data from sources."""
        if sources is None:
            sources = ["database", "cache", "external"]

        results = []
        for source in sources:
            result = self._retrieve_from_source(source, query, limit)
            results.append(result)

        return sorted(results, key=lambda x: x.relevance_score, reverse=True)

    def _retrieve_from_source(
        self,
        source: str,
        query: str,
        limit: int,
    ) -> RetrievalResult:
        """Retrieve from specific source."""
        if source == "database":
            data = {
                "rows": [
                    {"id": i, "content": f"Database result {i}"}
                    for i in range(min(limit, 3))
                ]
            }
            relevance = 0.95
        elif source == "cache":
            data = {
                "entries": [
                    {"key": f"cache_key_{i}", "value": f"Cached value {i}"}
                    for i in range(min(limit, 2))
                ]
            }
            relevance = 0.85
        else:
            data = {
                "external": [
                    {"source_id": i, "content": f"External data {i}"}
                    for i in range(min(limit, 2))
                ]
            }
            relevance = 0.75

        return RetrievalResult(
            source=source,
            data=data,
            relevance_score=relevance,
        )


class ClassifierService:
    """Service for classification tasks."""

    def classify(
        self,
        text: str,
        categories: list = None,
    ) -> ClassificationResult:
        """Classify text into categories."""
        if categories is None:
            categories = ["general", "technical", "business", "other"]

        # Simple heuristic-based classification
        scores = self._compute_scores(text, categories)
        best_category = max(scores, key=scores.get)

        return ClassificationResult(
            category=best_category,
            confidence=scores[best_category],
            details={"scores": scores},
        )

    def _compute_scores(
        self,
        text: str,
        categories: list,
    ) -> Dict[str, float]:
        """Compute classification scores."""
        keywords = {
            "technical": ["code", "api", "database", "server", "algorithm"],
            "business": ["revenue", "profit", "market", "customer", "sales"],
            "general": ["hello", "world", "test", "example", "sample"],
        }

        text_lower = text.lower()
        scores = {cat: 0.25 for cat in categories}

        for cat, keywords_list in keywords.items():
            if cat in categories:
                match_count = sum(1 for kw in keywords_list if kw in text_lower)
                scores[cat] = min(0.95, 0.25 + match_count * 0.15)

        return scores


# Global service instances
retriever_service = RetrieverService()
classifier_service = ClassifierService()
