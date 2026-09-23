from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
from app.config import settings
from app.models import (
    WorkflowRequest,
    WorkflowResponse,
    HealthResponse,
)
from app.workflows.ai_workflow import AIWorkflow
from app.monitoring.tracing import trace_manager
from app.monitoring.metrics import metrics_collector
from app.services.budget import budget_guard
from app.utils.errors import BudgetExceededError

# Configure logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    description="Production AI Workflow Automation API",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize workflow
workflow = AIWorkflow()


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=settings.API_VERSION,
        services={
            "api": "running",
            "tracing": "enabled" if settings.ENABLE_TRACING else "disabled",
            "metrics": "enabled" if settings.ENABLE_METRICS else "disabled",
            "budget": budget_guard.status()["mode"],
        },
    )


@app.post("/api/v1/workflows/execute", response_model=WorkflowResponse)
async def execute_workflow(request: WorkflowRequest):
    """Execute a workflow."""
    try:
        logger.info(f"Executing workflow: {request.workflow_id}")

        response = workflow.execute(
            workflow_id=request.workflow_id,
            input_data=request.input_data,
            metadata=request.metadata,
        )

        return response

    except BudgetExceededError as e:
        # 402 so clients/agents stop instead of retrying a 5xx
        raise HTTPException(
            status_code=402,
            detail={
                "error": "budget_exceeded",
                "message": str(e),
                "scope": e.scope,
                "spent_eur": round(e.spent_eur, 4),
                "limit_eur": e.limit_eur,
            },
        )
    except Exception as e:
        logger.error(f"Error executing workflow: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/workflows/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    """Get workflow status and metrics."""
    try:
        stats = metrics_collector.get_workflow_stats(workflow_id)
        if not stats:
            raise HTTPException(
                status_code=404,
                detail=f"No data found for workflow {workflow_id}",
            )
        return stats
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting workflow status: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/monitoring/metrics")
async def get_metrics():
    """Get all metrics."""
    try:
        return metrics_collector.get_all_metrics()
    except Exception as e:
        logger.error(f"Error retrieving metrics: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/budget")
async def get_budget():
    """Current AI spend against the configured limits."""
    return budget_guard.status()


@app.get("/api/v1/monitoring/traces/{trace_id}")
async def get_trace(trace_id: str):
    """Get trace details."""
    try:
        trace_events = trace_manager.get_trace(trace_id)
        if not trace_events:
            raise HTTPException(
                status_code=404,
                detail=f"Trace {trace_id} not found",
            )

        return {
            "trace_id": trace_id,
            "events": [
                {
                    "timestamp": e.timestamp,
                    "event_type": e.event_type,
                    "component": e.component,
                    "duration_ms": e.duration_ms,
                    "metadata": e.metadata,
                }
                for e in trace_events
            ],
            "summary": trace_manager.get_trace_summary(trace_id),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving trace: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/monitoring/traces")
async def list_traces():
    """List all available traces."""
    try:
        return {
            "total_traces": len(trace_manager.traces),
            "trace_ids": list(trace_manager.traces.keys()),
        }
    except Exception as e:
        logger.error(f"Error listing traces: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Global exception handler."""
    logger.error(f"Unexpected error: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
    )
