import pytest
from app.workflows.tools import tool_executor
from app.services.retrieval import retriever_service, classifier_service
from app.monitoring.metrics import metrics_collector


def test_tool_executor_search():
    """Test tool executor for search."""
    result = tool_executor.execute(
        tool_name="search_database",
        parameters={"query": "test", "limit": 5},
    )
    assert result.status == "success"
    assert result.tool_name == "search_database"
    assert result.result is not None


def test_tool_executor_invalid_tool():
    """Test tool executor with invalid tool."""
    result = tool_executor.execute(
        tool_name="nonexistent_tool",
        parameters={},
    )
    assert result.status == "error"
    assert "not found" in result.error


def test_retriever_service():
    """Test retriever service."""
    results = retriever_service.retrieve(
        query="test query",
        sources=["database", "cache"],
        limit=5,
    )
    assert len(results) == 2
    assert all(hasattr(r, 'relevance_score') for r in results)


def test_classifier_service():
    """Test classifier service."""
    result = classifier_service.classify(
        text="This is a technical document about APIs and databases",
    )
    assert result.category in ["general", "technical", "business", "other"]
    assert 0 <= result.confidence <= 1


def test_metrics_collection():
    """Test metrics collection."""
    metrics_collector.record_workflow_execution(
        workflow_id="test",
        duration_ms=100.0,
        status="success",
    )
    stats = metrics_collector.get_workflow_stats("test")
    assert stats["total_executions"] == 1
    assert stats["success_rate"] == 1.0
