import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.models import WorkflowStatus

client = TestClient(app)


def test_health_check():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


def test_execute_workflow():
    """Test workflow execution."""
    response = client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "test_workflow",
            "input_data": {"text": "This is a technical document about code and algorithms"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_id"] == "test_workflow"
    assert data["status"] == "success"
    assert "result" in data
    assert "trace_id" in data


def test_execute_workflow_with_metadata():
    """Test workflow with metadata."""
    response = client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "test_with_metadata",
            "input_data": {"text": "Sample text"},
            "metadata": {"source": "test", "priority": "high"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


def test_get_workflow_status():
    """Test getting workflow status."""
    # First execute a workflow
    client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "status_test",
            "input_data": {"text": "Test document"},
        },
    )

    # Then get its status
    response = client.get("/api/v1/workflows/status_test/status")
    assert response.status_code == 200
    data = response.json()
    assert "total_executions" in data
    assert data["success_rate"] == 1.0


def test_get_metrics():
    """Test getting metrics."""
    response = client.get("/api/v1/monitoring/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "total_workflows" in data
    assert "latency_p50" in data


def test_get_traces():
    """Test getting traces."""
    response = client.get("/api/v1/monitoring/traces")
    assert response.status_code == 200
    data = response.json()
    assert "total_traces" in data
    assert "trace_ids" in data


def test_get_trace_detail():
    """Test getting trace details."""
    # Execute a workflow to generate a trace
    response = client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "trace_test",
            "input_data": {"text": "Test"},
        },
    )
    trace_id = response.json()["trace_id"]

    # Get trace details
    response = client.get(f"/api/v1/monitoring/traces/{trace_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["trace_id"] == trace_id
    assert "events" in data
    assert "summary" in data


def test_classification_result():
    """Test classification within workflow."""
    response = client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "classification_test",
            "input_data": {"text": "API and database are important for development"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    result = data["result"]
    assert "classification" in result
    assert "category" in result["classification"]
    assert "confidence" in result["classification"]


def test_retrieval_results():
    """Test retrieval in workflow."""
    response = client.post(
        "/api/v1/workflows/execute",
        json={
            "workflow_id": "retrieval_test",
            "input_data": {"text": "search query"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    result = data["result"]
    assert "retrieved_data" in result
    assert len(result["retrieved_data"]) > 0
