import logging
import sys
import uuid
from contextvars import ContextVar

from prometheus_client import Counter, Histogram
from pythonjsonlogger.json import JsonFormatter

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="")


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(CorrelationFilter())
    handler.setFormatter(
        JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s %(correlation_id)s",
            rename_fields={"levelname": "level", "asctime": "timestamp"},
        )
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


class CorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_id_var.get() or "-"
        return True


def new_correlation_id() -> str:
    return f"corr-{uuid.uuid4().hex}"


HTTP_REQUESTS_TOTAL = Counter(
    "mlops_http_requests_total",
    "HTTP requests handled by the control-plane API.",
    ["method", "route", "status"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "mlops_http_request_duration_seconds",
    "HTTP request duration for the control-plane API.",
    ["method", "route"],
)
DEPLOYMENT_COMMANDS_TOTAL = Counter(
    "mlops_deployment_commands_total",
    "Deployment commands accepted by operation and environment.",
    ["operation", "environment"],
)
