import uuid
import time
import logging
from typing import Dict, List, Any
from datetime import datetime
from app.models import TraceEvent

logger = logging.getLogger(__name__)


class TraceManager:
    """Manages request tracing and collection."""

    def __init__(self):
        self.traces: Dict[str, List[TraceEvent]] = {}

    def create_trace_id(self) -> str:
        """Generate unique trace ID."""
        return str(uuid.uuid4())

    def start_trace(self, trace_id: str) -> None:
        """Initialize trace for request."""
        if trace_id not in self.traces:
            self.traces[trace_id] = []

    def add_event(
        self,
        trace_id: str,
        event_type: str,
        component: str,
        duration_ms: float = None,
        metadata: Dict[str, Any] = None,
    ) -> None:
        """Add event to trace."""
        if trace_id not in self.traces:
            self.start_trace(trace_id)

        event = TraceEvent(
            timestamp=time.time(),
            event_type=event_type,
            component=component,
            duration_ms=duration_ms,
            metadata=metadata or {},
        )
        self.traces[trace_id].append(event)

    def get_trace(self, trace_id: str) -> List[TraceEvent]:
        """Retrieve trace events."""
        return self.traces.get(trace_id, [])

    def get_trace_summary(self, trace_id: str) -> Dict[str, Any]:
        """Get summary statistics for a trace."""
        events = self.get_trace(trace_id)
        if not events:
            return {}

        total_duration = sum(e.duration_ms or 0 for e in events)
        return {
            "trace_id": trace_id,
            "total_events": len(events),
            "total_duration_ms": total_duration,
            "event_types": list(set(e.event_type for e in events)),
            "components": list(set(e.component for e in events)),
        }


# Global trace manager instance
trace_manager = TraceManager()
