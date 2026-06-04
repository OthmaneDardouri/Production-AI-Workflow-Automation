import logging
from typing import Dict, List, Any
from app.models import ToolResult

logger = logging.getLogger(__name__)


class ToolExecutor:
    """Executes tools with error handling and monitoring."""

    def __init__(self):
        self.available_tools = {
            "search_database": self._search_database_tool,
            "fetch_external_api": self._fetch_external_api_tool,
            "classify_text": self._classify_text_tool,
            "extract_entities": self._extract_entities_tool,
        }

    def execute(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
    ) -> ToolResult:
        """Execute a tool with the given parameters."""
        logger.info(f"Executing tool: {tool_name} with params: {parameters}")

        if tool_name not in self.available_tools:
            return ToolResult(
                tool_name=tool_name,
                status="error",
                error=f"Tool '{tool_name}' not found",
                execution_time_ms=0,
            )

        try:
            tool_func = self.available_tools[tool_name]
            import time
            start_time = time.time()
            result = tool_func(parameters)
            execution_time = (time.time() - start_time) * 1000

            return ToolResult(
                tool_name=tool_name,
                status="success",
                result=result,
                execution_time_ms=execution_time,
            )
        except Exception as e:
            logger.error(f"Tool execution failed: {str(e)}")
            return ToolResult(
                tool_name=tool_name,
                status="error",
                error=str(e),
                execution_time_ms=0,
            )

    def _search_database_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Search database tool."""
        query = params.get("query", "")
        limit = params.get("limit", 10)
        return {
            "query": query,
            "results": [
                {"id": i, "title": f"Result {i}", "relevance": 0.9 - i * 0.05}
                for i in range(min(limit, 5))
            ],
        }

    def _fetch_external_api_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch external API tool."""
        endpoint = params.get("endpoint", "")
        method = params.get("method", "GET")
        return {
            "endpoint": endpoint,
            "method": method,
            "status": "success",
            "data": {"message": "API response"},
        }

    def _classify_text_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Classify text tool."""
        text = params.get("text", "")
        categories = ["category_a", "category_b", "category_c"]
        return {
            "text": text[:50],
            "classifications": [
                {"category": cat, "confidence": 0.85 - i * 0.1}
                for i, cat in enumerate(categories)
            ],
        }

    def _extract_entities_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Extract entities tool."""
        text = params.get("text", "")
        return {
            "text": text[:50],
            "entities": [
                {"type": "PERSON", "value": "John Doe", "confidence": 0.95},
                {"type": "ORG", "value": "Tech Corp", "confidence": 0.88},
            ],
        }


# Global tool executor instance
tool_executor = ToolExecutor()
