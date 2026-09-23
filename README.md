# Production AI Workflow Automation

A production-grade AI workflow automation system built with FastAPI and Python, featuring multi-step AI orchestration, tool use, retries, structured outputs, retrieval, and comprehensive observability.

## Features

- **Multi-Step AI Workflows**: Orchestrate complex AI tasks with state management
- **Tool Use & Retries**: Built-in retry logic with exponential backoff for reliability
- **Structured Outputs**: Type-safe response handling with Pydantic models
- **Retrieval & Classification**: Mixed data source querying and intelligent classification
- **Tracing & Monitoring**: Request tracing, latency tracking, and quality metrics
- **Docker Ready**: Complete containerization for deployment
- **REST API**: Clean FastAPI endpoints for workflow triggers

## Quick Start

### Prerequisites
- Python 3.10+
- Docker & Docker Compose (optional)
- OpenAI API key (for LLM functionality)

### Local Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/ai-workflow-automation.git
cd ai-workflow-automation

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY="your-key-here"
export LOG_LEVEL="INFO"

# Run the server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### Docker Setup

```bash
docker-compose up --build
```

## Project Structure

```
.
├── app/
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py               # Configuration and environment variables
│   ├── models.py               # Pydantic models for request/response
│   ├── workflows/
│   │   ├── __init__.py
│   │   ├── base.py             # Base workflow class
│   │   ├── ai_workflow.py      # AI orchestration logic
│   │   └── tools.py            # Tool definitions and executors
│   ├── services/
│   │   ├── __init__.py
│   │   ├── llm_service.py      # LLM interactions
│   │   ├── retrieval.py        # Data retrieval logic
│   │   └── classifier.py       # Classification logic
│   ├── monitoring/
│   │   ├── __init__.py
│   │   ├── tracing.py          # Request tracing
│   │   ├── metrics.py          # Metrics collection
│   │   └── logger.py           # Structured logging
│   └── utils/
│       ├── __init__.py
│       ├── retry.py            # Retry logic with exponential backoff
│       └── errors.py           # Custom exceptions
├── tests/
│   ├── __init__.py
│   ├── test_workflows.py       # Workflow tests
│   ├── test_services.py        # Service tests
│   └── conftest.py             # Pytest configuration
├── docker/
│   └── Dockerfile              # Docker image definition
├── .env.example                # Environment variables template
├── docker-compose.yml          # Docker Compose configuration
├── requirements.txt            # Python dependencies
├── pytest.ini                  # Pytest configuration
└── README.md                   # This file
```

## API Endpoints

### Health Check
```bash
GET /health
```

### Execute Workflow
```bash
POST /api/v1/workflows/execute
Content-Type: application/json

{
  "workflow_id": "document_classification",
  "input": {
    "document_text": "...",
    "metadata": {...}
  }
}
```

### Get Workflow Status
```bash
GET /api/v1/workflows/{workflow_id}/status
```

### Retrieve Analytics
```bash
GET /api/v1/monitoring/metrics
GET /api/v1/monitoring/traces
```

## Configuration

All configuration is managed through environment variables in `.env`:

```env
# API Settings
API_TITLE="AI Workflow Automation"
LOG_LEVEL="INFO"

# LLM Configuration
OPENAI_API_KEY="your-key"
MODEL="gpt-4"
MAX_TOKENS=2000

# Retry Configuration
MAX_RETRIES=3
RETRY_DELAY_MS=1000

# Monitoring
ENABLE_TRACING=true
TRACE_SAMPLE_RATE=1.0
```

## Budget Protection (AI spend limit)

A `BudgetGuard` (`app/services/budget.py`) checks every workflow **before** it spends money, using the worst-case cost (full prompt + `MAX_TOKENS` of output):

| Spend this month | What happens |
|---|---|
| below 80 EUR | normal: uses `MODEL` |
| 80 to 100 EUR (soft limit) | degraded: switches to `FALLBACK_MODEL` with `FALLBACK_MAX_TOKENS` |
| a call would pass 100 EUR, or the daily cap | blocked: HTTP `402 budget_exceeded`, and the call is never retried |
| one call costs more than `BUDGET_PER_REQUEST_EUR` | blocked: stops runaway prompts |

Spend is saved to `BUDGET_STATE_FILE`, so restarting the server does not reset it. Counters reset automatically each day and each month (UTC). Check the current state at `GET /api/v1/budget`.

```bash
BUDGET_MONTHLY_EUR=100
BUDGET_DAILY_EUR=10          # stops one bad day from eating the whole month
BUDGET_PER_REQUEST_EUR=0.50
BUDGET_SOFT_LIMIT_PCT=0.80
FALLBACK_MODEL=gpt-4o-mini
FALLBACK_MAX_TOKENS=500
BUDGET_STATE_FILE=./budget_state.json
```

> Also set a hard monthly usage limit in your OpenAI billing settings. That limit is enforced by the provider, so it still protects you if this app is bypassed or its state file is lost.

## Usage Examples

### Basic Workflow Execution

```python
from app.workflows.ai_workflow import AIWorkflow

workflow = AIWorkflow()
result = workflow.execute(
    workflow_id="classification",
    input_data={"text": "Sample document"}
)
print(result)
```

### With Tool Use

```python
from app.workflows.tools import ToolExecutor

executor = ToolExecutor()
tool_result = executor.execute(
    tool_name="search_database",
    parameters={"query": "user data"}
)
```

### With Retries

```python
from app.utils.retry import retry_with_backoff

@retry_with_backoff(max_retries=3, delay_ms=1000)
def call_external_api():
    # Your code here
    pass
```

## Monitoring & Observability

### Tracing
Automatic request tracing captures:
- Request ID
- Workflow execution time
- Tool execution time
- LLM call latency
- Error tracking

View traces at `/api/v1/monitoring/traces`

### Metrics
Quality metrics tracked:
- Workflow success rate
- Average latency (p50, p95, p99)
- Tool reliability
- Classification accuracy (when applicable)

View metrics at `/api/v1/monitoring/metrics`

### Logging
Structured logging with context:
```
{
  "timestamp": "2024-06-04T10:30:00Z",
  "level": "INFO",
  "request_id": "uuid-xxx",
  "component": "workflow",
  "message": "Workflow started",
  "metadata": {...}
}
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_workflows.py -v
```

## Development

### Install Development Dependencies
```bash
pip install -r requirements-dev.txt
```

### Code Quality
```bash
# Format code
black app tests

# Lint
ruff check app tests

# Type checking
mypy app
```

## Production Deployment

### Docker Image
```bash
docker build -t ai-workflow-automation:latest .
docker run -e OPENAI_API_KEY="xxx" -p 8000:8000 ai-workflow-automation:latest
```

### Environment Variables for Production
- Set `LOG_LEVEL=WARNING`
- Enable `ENABLE_TRACING=true` for monitoring
- Use production-grade database for state persistence
- Configure appropriate `MAX_RETRIES` based on SLA

## Performance Considerations

- Workflows are designed for latency < 5s
- Retry logic uses exponential backoff to avoid cascading failures
- Structured outputs reduce parsing overhead
- Tracing is sampled (configurable) to minimize overhead

## Troubleshooting

### Workflow Fails with Tool Error
1. Check tool configuration in `app/workflows/tools.py`
2. Verify external service connectivity
3. Review logs with trace ID for detailed error context

### High Latency
1. Check LLM model performance
2. Review retrieval query performance
3. Analyze trace metrics for bottlenecks

### Classifier Accuracy Issues
1. Review training data quality
2. Check input preprocessing
3. Analyze misclassified samples

## Contributing

1. Create a feature branch
2. Write tests for new functionality
3. Ensure all tests pass
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions, please open a GitHub issue.
