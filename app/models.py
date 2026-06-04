from pydantic import BaseModel
from typing import Any, Dict, Optional
from enum import Enum


class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    RETRY = "retry"


class WorkflowRequest(BaseModel):
    """Request to execute a workflow."""
    workflow_id: str
    input_data: Dict[str, Any]
    metadata: Optional[Dict[str, Any]] = None


class WorkflowResponse(BaseModel):
    """Response from workflow execution."""
    workflow_id: str
    status: WorkflowStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time_ms: float
    trace_id: str


class ToolCall(BaseModel):
    """A tool invocation."""
    tool_name: str
    parameters: Dict[str, Any]


class ToolResult(BaseModel):
    """Result from tool execution."""
    tool_name: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time_ms: float


class ClassificationResult(BaseModel):
    """Classification result."""
    category: str
    confidence: float
    details: Optional[Dict[str, Any]] = None


class RetrievalResult(BaseModel):
    """Retrieval result from data sources."""
    source: str
    data: Dict[str, Any]
    relevance_score: float


class TraceEvent(BaseModel):
    """Single trace event."""
    timestamp: float
    event_type: str
    component: str
    duration_ms: Optional[float] = None
    metadata: Dict[str, Any]


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    services: Dict[str, str]
