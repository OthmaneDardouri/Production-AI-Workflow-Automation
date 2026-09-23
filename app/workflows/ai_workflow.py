import logging
from typing import Dict, Any, List
import time
from app.models import WorkflowResponse, WorkflowStatus
from app.workflows.tools import tool_executor
from app.services.retrieval import retriever_service, classifier_service
from app.monitoring.tracing import trace_manager
from app.monitoring.metrics import metrics_collector
from app.utils.retry import retry_with_backoff
from app.services.budget import budget_guard, estimate_tokens
from app.config import settings

logger = logging.getLogger(__name__)


class AIWorkflow:
    """Multi-step AI workflow orchestration."""

    def __init__(self):
        self.workflow_steps = [
            "retrieve_context",
            "classify_input",
            "execute_tools",
            "aggregate_results",
        ]

    @retry_with_backoff(max_retries=3)
    def execute(
        self,
        workflow_id: str,
        input_data: Dict[str, Any],
        metadata: Dict[str, Any] = None,
    ) -> WorkflowResponse:
        """Execute multi-step AI workflow."""
        trace_id = trace_manager.create_trace_id()
        trace_manager.start_trace(trace_id)

        start_time = time.time()
        logger.info(f"Starting workflow {workflow_id} with trace_id {trace_id}")

        # Budget check happens before any paid work and outside the try block,
        # so BudgetExceededError reaches the API layer instead of becoming a
        # generic failure.
        input_tokens = estimate_tokens(input_data.get("text", ""))
        budget = budget_guard.authorize(
            model=settings.MODEL,
            input_tokens=input_tokens,
            max_tokens=settings.MAX_TOKENS,
        )
        trace_manager.add_event(
            trace_id,
            "budget_authorized",
            "budget",
            metadata={
                "model": budget.model,
                "max_tokens": budget.max_tokens,
                "estimated_cost_eur": budget.estimated_cost_eur,
                "degraded": budget.degraded,
            },
        )

        try:
            # Step 1: Retrieve context
            trace_manager.add_event(
                trace_id,
                "step_started",
                "workflow",
                metadata={"step": "retrieve_context"},
            )
            context_start = time.time()
            retrieved_data = retriever_service.retrieve(
                query=input_data.get("text", ""),
                limit=5,
            )
            context_time = (time.time() - context_start) * 1000
            trace_manager.add_event(
                trace_id,
                "step_completed",
                "retrieval",
                duration_ms=context_time,
                metadata={"results_count": len(retrieved_data)},
            )

            # Step 2: Classify input
            trace_manager.add_event(
                trace_id,
                "step_started",
                "workflow",
                metadata={"step": "classify_input"},
            )
            classify_start = time.time()
            classification = classifier_service.classify(
                text=input_data.get("text", ""),
            )
            classify_time = (time.time() - classify_start) * 1000
            trace_manager.add_event(
                trace_id,
                "step_completed",
                "classifier",
                duration_ms=classify_time,
                metadata={"category": classification.category},
            )

            # Step 3: Execute tools
            trace_manager.add_event(
                trace_id,
                "step_started",
                "workflow",
                metadata={"step": "execute_tools"},
            )
            tools_start = time.time()
            tool_results = []
            for tool_name in ["search_database", "classify_text"]:
                tool_result = tool_executor.execute(
                    tool_name=tool_name,
                    parameters={"query": input_data.get("text", ""), "limit": 5},
                )
                tool_results.append(tool_result)
                metrics_collector.record_tool_call(
                    tool_name=tool_name,
                    duration_ms=tool_result.execution_time_ms,
                    status=tool_result.status,
                )
            tools_time = (time.time() - tools_start) * 1000
            trace_manager.add_event(
                trace_id,
                "step_completed",
                "tools",
                duration_ms=tools_time,
                metadata={"tools_executed": len(tool_results)},
            )

            # Step 4: Aggregate results
            trace_manager.add_event(
                trace_id,
                "step_started",
                "workflow",
                metadata={"step": "aggregate_results"},
            )
            result = {
                "retrieved_data": [
                    {
                        "source": r.source,
                        "score": r.relevance_score,
                        "data": r.data,
                    }
                    for r in retrieved_data
                ],
                "classification": {
                    "category": classification.category,
                    "confidence": classification.confidence,
                },
                "tool_results": [
                    {
                        "tool": tr.tool_name,
                        "status": tr.status,
                        "result": tr.result,
                    }
                    for tr in tool_results
                ],
            }

            # No real LLM call yet: charge the worst case. When the OpenAI call
            # is added, pass response.usage.prompt_tokens / completion_tokens.
            cost_eur = budget_guard.record(
                model=budget.model,
                input_tokens=input_tokens,
                output_tokens=budget.max_tokens,
            )
            result["budget"] = {
                "model": budget.model,
                "degraded": budget.degraded,
                "cost_eur": round(cost_eur, 6),
            }

            execution_time = (time.time() - start_time) * 1000
            trace_manager.add_event(
                trace_id,
                "workflow_completed",
                "workflow",
                duration_ms=execution_time,
            )

            # Record metrics
            metrics_collector.record_workflow_execution(
                workflow_id=workflow_id,
                duration_ms=execution_time,
                status="success",
            )

            logger.info(
                f"Workflow {workflow_id} completed in {execution_time:.2f}ms"
            )

            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.SUCCESS,
                result=result,
                execution_time_ms=execution_time,
                trace_id=trace_id,
            )

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            error_msg = str(e)

            trace_manager.add_event(
                trace_id,
                "workflow_failed",
                "workflow",
                duration_ms=execution_time,
                metadata={"error": error_msg},
            )

            metrics_collector.record_workflow_execution(
                workflow_id=workflow_id,
                duration_ms=execution_time,
                status="failed",
                error=error_msg,
            )

            logger.error(
                f"Workflow {workflow_id} failed: {error_msg}",
                exc_info=True,
            )

            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.FAILED,
                error=error_msg,
                execution_time_ms=execution_time,
                trace_id=trace_id,
            )
