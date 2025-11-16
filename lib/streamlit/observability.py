# Copyright (c) Streamlit Inc. (2018-2022) Snowflake Inc. (2022-2025)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Enterprise observability and metrics collection for Streamlit.

This module provides structured logging, metrics collection, and distributed
tracing capabilities for production deployments.
"""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Final

from streamlit import config
from streamlit.logger import get_logger

if TYPE_CHECKING:
    from collections.abc import Iterator

_LOGGER: Final = get_logger(__name__)


class MetricType(Enum):
    """Types of metrics that can be collected."""

    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"


@dataclass
class Metric:
    """Represents a single metric data point."""

    name: str
    value: float
    metric_type: MetricType
    timestamp: datetime = field(default_factory=datetime.utcnow)
    tags: dict[str, str] = field(default_factory=dict)
    unit: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert metric to dictionary for serialization."""
        return {
            "name": self.name,
            "value": self.value,
            "type": self.metric_type.value,
            "timestamp": self.timestamp.isoformat(),
            "tags": self.tags,
            "unit": self.unit,
        }


@dataclass
class StructuredLog:
    """Structured log entry for better log parsing and analysis."""

    level: str
    message: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    context: dict[str, Any] = field(default_factory=dict)
    trace_id: str | None = None
    span_id: str | None = None

    def to_json(self) -> str:
        """Convert log to JSON string."""
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        return json.dumps(data)


class MetricsCollector:
    """Collects and exports metrics for observability."""

    def __init__(self) -> None:
        """Initialize the metrics collector."""
        self._metrics: list[Metric] = []
        self._enabled = config.get_option("server.enableMetrics")

    def record_counter(
        self,
        name: str,
        value: float = 1.0,
        tags: dict[str, str] | None = None,
    ) -> None:
        """Record a counter metric.

        Parameters
        ----------
        name : str
            The metric name
        value : float
            The value to increment by (default: 1.0)
        tags : dict[str, str] | None
            Optional tags for the metric
        """
        if not self._enabled:
            return

        metric = Metric(
            name=name,
            value=value,
            metric_type=MetricType.COUNTER,
            tags=tags or {},
        )
        self._metrics.append(metric)
        _LOGGER.debug(f"Recorded counter: {name}={value} {tags}")

    def record_gauge(
        self,
        name: str,
        value: float,
        tags: dict[str, str] | None = None,
        unit: str = "",
    ) -> None:
        """Record a gauge metric.

        Parameters
        ----------
        name : str
            The metric name
        value : float
            The current value
        tags : dict[str, str] | None
            Optional tags for the metric
        unit : str
            Optional unit of measurement
        """
        if not self._enabled:
            return

        metric = Metric(
            name=name,
            value=value,
            metric_type=MetricType.GAUGE,
            tags=tags or {},
            unit=unit,
        )
        self._metrics.append(metric)
        _LOGGER.debug(f"Recorded gauge: {name}={value}{unit} {tags}")

    @contextmanager
    def timer(
        self,
        name: str,
        tags: dict[str, str] | None = None,
    ) -> Iterator[None]:
        """Context manager for timing operations.

        Parameters
        ----------
        name : str
            The metric name
        tags : dict[str, str] | None
            Optional tags for the metric

        Example
        -------
        >>> with metrics.timer("database_query", {"table": "users"}):
        ...     # Your code here
        ...     pass
        """
        if not self._enabled:
            yield
            return

        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            metric = Metric(
                name=name,
                value=duration,
                metric_type=MetricType.TIMER,
                tags=tags or {},
                unit="seconds",
            )
            self._metrics.append(metric)
            _LOGGER.debug(f"Timed operation: {name}={duration:.4f}s {tags}")

    def get_metrics(self) -> list[dict[str, Any]]:
        """Get all collected metrics.

        Returns
        -------
        list[dict[str, Any]]
            List of metrics as dictionaries
        """
        return [m.to_dict() for m in self._metrics]

    def clear_metrics(self) -> None:
        """Clear all collected metrics."""
        self._metrics.clear()

    def export_metrics(self) -> str:
        """Export metrics as JSON.

        Returns
        -------
        str
            JSON string of all metrics
        """
        return json.dumps(self.get_metrics(), indent=2)


class StructuredLogger:
    """Provides structured logging capabilities."""

    @staticmethod
    def log_structured(
        level: str,
        message: str,
        context: dict[str, Any] | None = None,
        trace_id: str | None = None,
    ) -> None:
        """Log a structured log entry.

        Parameters
        ----------
        level : str
            Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        message : str
            The log message
        context : dict[str, Any] | None
            Additional context for the log
        trace_id : str | None
            Optional trace ID for distributed tracing
        """
        log_entry = StructuredLog(
            level=level,
            message=message,
            context=context or {},
            trace_id=trace_id,
        )

        # Log as JSON if structured logging is enabled
        if config.get_option("server.enableStructuredLogging"):
            _LOGGER.info(log_entry.to_json())
        else:
            # Fall back to regular logging
            log_message = f"{message} {context or ''}"
            getattr(_LOGGER, level.lower())(log_message)


# Global instances
_metrics_collector = MetricsCollector()
_structured_logger = StructuredLogger()


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector instance.

    Returns
    -------
    MetricsCollector
        The global metrics collector
    """
    return _metrics_collector


def get_structured_logger() -> StructuredLogger:
    """Get the global structured logger instance.

    Returns
    -------
    StructuredLogger
        The global structured logger
    """
    return _structured_logger


# Convenience functions
def record_metric(
    name: str,
    value: float,
    metric_type: MetricType = MetricType.GAUGE,
    tags: dict[str, str] | None = None,
) -> None:
    """Record a metric.

    Parameters
    ----------
    name : str
        The metric name
    value : float
        The metric value
    metric_type : MetricType
        The type of metric (default: GAUGE)
    tags : dict[str, str] | None
        Optional tags
    """
    collector = get_metrics_collector()

    if metric_type == MetricType.COUNTER:
        collector.record_counter(name, value, tags)
    elif metric_type == MetricType.GAUGE:
        collector.record_gauge(name, value, tags)
