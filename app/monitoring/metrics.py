import logging
from typing import Dict, Any
from collections import defaultdict
from datetime import datetime

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collects and aggregates metrics."""

    def __init__(self):
        self.workflow_executions: Dict[str, list] = defaultdict(list)
        self.tool_calls: Dict[str, list] = defaultdict(list)
        self.errors: list = []
        self.latencies: list = []

    def record_workflow_execution(
        self,
        workflow_id: str,
        duration_ms: float,
        status: str,
        error: str = None,
    ) -> None:
        """Record workflow execution metric."""
        self.workflow_executions[workflow_id].append(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "duration_ms": duration_ms,
                "status": status,
                "error": error,
            }
        )
        self.latencies.append(duration_ms)

    def record_tool_call(
        self,
        tool_name: str,
        duration_ms: float,
        status: str,
        error: str = None,
    ) -> None:
        """Record tool execution metric."""
        self.tool_calls[tool_name].append(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "duration_ms": duration_ms,
                "status": status,
                "error": error,
            }
        )

    def get_workflow_stats(self, workflow_id: str) -> Dict[str, Any]:
        """Get statistics for a workflow."""
        executions = self.workflow_executions.get(workflow_id, [])
        if not executions:
            return {}

        durations = [e["duration_ms"] for e in executions]
        success_count = sum(1 for e in executions if e["status"] == "success")

        return {
            "total_executions": len(executions),
            "success_count": success_count,
            "success_rate": success_count / len(executions),
            "avg_latency_ms": sum(durations) / len(durations),
            "min_latency_ms": min(durations),
            "max_latency_ms": max(durations),
        }

    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all collected metrics."""
        latencies = self.latencies if self.latencies else [0]
        sorted_latencies = sorted(latencies)

        return {
            "total_workflows": sum(len(v) for v in self.workflow_executions.values()),
            "total_tool_calls": sum(len(v) for v in self.tool_calls.values()),
            "total_errors": len(self.errors),
            "latency_p50": sorted_latencies[len(sorted_latencies) // 2],
            "latency_p95": sorted_latencies[int(len(sorted_latencies) * 0.95)],
            "latency_p99": sorted_latencies[int(len(sorted_latencies) * 0.99)],
            "avg_latency_ms": sum(latencies) / len(latencies),
            "workflows": {
                wf_id: self.get_workflow_stats(wf_id)
                for wf_id in self.workflow_executions.keys()
            },
        }


# Global metrics collector instance
metrics_collector = MetricsCollector()
