"""
Monitoring and metrics utilities for the Monoes CRM Telegram Bot.
"""

import time
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
from dataclasses import dataclass, field


@dataclass
class MetricPoint:
    """A single metric data point."""
    timestamp: datetime
    value: float
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class HealthCheck:
    """Health check result."""
    name: str
    status: str  # 'healthy', 'degraded', 'unhealthy'
    message: str
    timestamp: datetime
    response_time: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)


class MetricsCollector:
    """Collects and stores application metrics."""
    
    def __init__(self, max_points: int = 1000):
        """
        Initialize metrics collector.
        
        Args:
            max_points: Maximum number of points to keep per metric
        """
        self.max_points = max_points
        self.metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max_points))
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = defaultdict(float)
        self.logger = logging.getLogger(f"{__name__}.MetricsCollector")
    
    def record_counter(self, name: str, value: int = 1, labels: Dict[str, str] = None):
        """Record a counter metric."""
        if labels is None:
            labels = {}
        
        key = f"{name}:{':'.join(f'{k}={v}' for k, v in sorted(labels.items()))}"
        self.counters[key] += value
        
        # Also store as time series
        self.metrics[key].append(MetricPoint(
            timestamp=datetime.now(),
            value=self.counters[key],
            labels=labels
        ))
    
    def record_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a gauge metric."""
        if labels is None:
            labels = {}
        
        key = f"{name}:{':'.join(f'{k}={v}' for k, v in sorted(labels.items()))}"
        self.gauges[key] = value
        
        # Store as time series
        self.metrics[key].append(MetricPoint(
            timestamp=datetime.now(),
            value=value,
            labels=labels
        ))
    
    def record_histogram(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a histogram metric (stored as individual points)."""
        if labels is None:
            labels = {}
        
        key = f"{name}:{':'.join(f'{k}={v}' for k, v in sorted(labels.items()))}"
        self.metrics[key].append(MetricPoint(
            timestamp=datetime.now(),
            value=value,
            labels=labels
        ))
    
    def get_metric_summary(self, name: str, since: datetime = None) -> Dict[str, Any]:
        """Get summary statistics for a metric."""
        if since is None:
            since = datetime.now() - timedelta(hours=1)
        
        matching_keys = [k for k in self.metrics.keys() if k.startswith(f"{name}:")]
        if not matching_keys:
            return {}
        
        summary = {}
        for key in matching_keys:
            points = [p for p in self.metrics[key] if p.timestamp >= since]
            if not points:
                continue
            
            values = [p.value for p in points]
            summary[key] = {
                'count': len(values),
                'min': min(values),
                'max': max(values),
                'avg': sum(values) / len(values),
                'latest': values[-1] if values else None,
                'first_timestamp': points[0].timestamp,
                'last_timestamp': points[-1].timestamp
            }
        
        return summary
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all current metric values."""
        return {
            'counters': dict(self.counters),
            'gauges': dict(self.gauges),
            'time_series_count': {k: len(v) for k, v in self.metrics.items()}
        }


class HealthMonitor:
    """Monitors application health and performs health checks."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        """
        Initialize health monitor.
        
        Args:
            metrics_collector: Metrics collector instance
        """
        self.metrics = metrics_collector
        self.health_checks: Dict[str, HealthCheck] = {}
        self.logger = logging.getLogger(f"{__name__}.HealthMonitor")
        self._check_functions = {}
    
    def register_health_check(self, name: str, check_func: callable, interval: int = 60):
        """
        Register a health check function.
        
        Args:
            name: Name of the health check
            check_func: Async function that returns HealthCheck
            interval: Check interval in seconds
        """
        self._check_functions[name] = {
            'func': check_func,
            'interval': interval,
            'last_run': None
        }
        self.logger.info(f"Registered health check: {name} (interval: {interval}s)")
    
    async def run_health_check(self, name: str) -> HealthCheck:
        """Run a specific health check."""
        if name not in self._check_functions:
            return HealthCheck(
                name=name,
                status='unhealthy',
                message=f"Health check '{name}' not found",
                timestamp=datetime.now()
            )
        
        start_time = time.time()
        try:
            check_func = self._check_functions[name]['func']
            result = await check_func()
            response_time = time.time() - start_time
            
            if isinstance(result, HealthCheck):
                result.response_time = response_time
                self.health_checks[name] = result
            else:
                # Convert simple return to HealthCheck
                self.health_checks[name] = HealthCheck(
                    name=name,
                    status='healthy' if result else 'unhealthy',
                    message=str(result),
                    timestamp=datetime.now(),
                    response_time=response_time
                )
            
            # Record metrics
            self.metrics.record_histogram(
                'health_check_duration',
                response_time,
                {'check_name': name}
            )
            
            self.metrics.record_counter(
                'health_check_total',
                1,
                {'check_name': name, 'status': self.health_checks[name].status}
            )
            
            return self.health_checks[name]
            
        except Exception as e:
            response_time = time.time() - start_time
            error_check = HealthCheck(
                name=name,
                status='unhealthy',
                message=f"Health check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time=response_time,
                details={'error': str(e), 'error_type': type(e).__name__}
            )
            
            self.health_checks[name] = error_check
            self.logger.error(f"Health check '{name}' failed: {str(e)}")
            
            # Record error metrics
            self.metrics.record_counter(
                'health_check_errors',
                1,
                {'check_name': name, 'error_type': type(e).__name__}
            )
            
            return error_check
    
    async def run_all_health_checks(self) -> Dict[str, HealthCheck]:
        """Run all registered health checks."""
        results = {}
        for name in self._check_functions:
            results[name] = await self.run_health_check(name)
        return results
    
    def get_overall_health(self) -> str:
        """Get overall system health status."""
        if not self.health_checks:
            return 'unknown'
        
        statuses = [check.status for check in self.health_checks.values()]
        
        if all(status == 'healthy' for status in statuses):
            return 'healthy'
        elif any(status == 'unhealthy' for status in statuses):
            return 'unhealthy'
        else:
            return 'degraded'
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get a summary of all health checks."""
        return {
            'overall_status': self.get_overall_health(),
            'checks': {name: {
                'status': check.status,
                'message': check.message,
                'timestamp': check.timestamp.isoformat(),
                'response_time': check.response_time
            } for name, check in self.health_checks.items()},
            'last_updated': datetime.now().isoformat()
        }


class PerformanceTracker:
    """Tracks performance metrics for bot operations."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        """
        Initialize performance tracker.
        
        Args:
            metrics_collector: Metrics collector instance
        """
        self.metrics = metrics_collector
        self.logger = logging.getLogger(f"{__name__}.PerformanceTracker")
    
    def track_command_execution(self, command: str, user_id: int, duration: float, success: bool):
        """Track command execution metrics."""
        labels = {
            'command': command,
            'status': 'success' if success else 'error'
        }
        
        # Record execution time
        self.metrics.record_histogram('command_duration', duration, labels)
        
        # Record execution count
        self.metrics.record_counter('command_executions', 1, labels)
        
        # Record per-user metrics (without user_id in labels for privacy)
        self.metrics.record_counter('user_commands', 1, {'command': command})
    
    def track_website_check(self, url: str, status_code: Optional[int], duration: float, success: bool):
        """Track website check metrics."""
        labels = {
            'url_domain': url.split('/')[2] if '://' in url else 'unknown',
            'status': 'success' if success else 'error'
        }
        
        if status_code:
            labels['status_code'] = str(status_code)
        
        # Record check duration
        self.metrics.record_histogram('website_check_duration', duration, labels)
        
        # Record check count
        self.metrics.record_counter('website_checks', 1, labels)
        
        # Record availability gauge
        self.metrics.record_gauge('website_availability', 1.0 if success else 0.0, {
            'url_domain': labels['url_domain']
        })
    
    def track_user_activity(self, user_id: int, action: str):
        """Track user activity metrics."""
        # Don't include user_id in labels for privacy
        self.metrics.record_counter('user_actions', 1, {'action': action})
        
        # Track unique users (approximate)
        self.metrics.record_gauge('active_users_sample', float(user_id % 1000))
    
    def get_performance_summary(self, hours: int = 1) -> Dict[str, Any]:
        """Get performance summary for the last N hours."""
        since = datetime.now() - timedelta(hours=hours)
        
        return {
            'command_performance': self.metrics.get_metric_summary('command_duration', since),
            'website_check_performance': self.metrics.get_metric_summary('website_check_duration', since),
            'command_counts': self.metrics.get_metric_summary('command_executions', since),
            'website_check_counts': self.metrics.get_metric_summary('website_checks', since),
            'user_activity': self.metrics.get_metric_summary('user_actions', since)
        }


# Global instances
metrics_collector = MetricsCollector()
health_monitor = HealthMonitor(metrics_collector)
performance_tracker = PerformanceTracker(metrics_collector)