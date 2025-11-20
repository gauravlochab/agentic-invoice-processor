"""
Prometheus metrics for observability.
Phase 9 - Analytics & Observability
"""
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from typing import Dict

# Counters
invoices_ingested_counter = Counter(
    'invoices_ingested_total',
    'Total number of invoices ingested',
    ['source']  # gmail, outlook, gdrive, s3, upload
)

invoices_processed_counter = Counter(
    'invoices_processed_total',
    'Total number of invoices processed by stage',
    ['stage', 'status']  # stage: ocr/extraction/validation, status: success/failed
)

invoices_approved_counter = Counter(
    'invoices_approved_total',
    'Total number of approved invoices',
    ['stage']  # accuracy, compliance, senior
)

invoices_rejected_counter = Counter(
    'invoices_rejected_total',
    'Total number of rejected invoices',
    ['stage']  # accuracy, compliance, senior
)

# Histograms for latency tracking
ocr_duration_histogram = Histogram(
    'ocr_duration_seconds',
    'Time spent on OCR processing',
    buckets=[0.5, 1, 2, 5, 10, 30, 60, 120]
)

extraction_duration_histogram = Histogram(
    'extraction_duration_seconds',
    'Time spent on LLM extraction',
    buckets=[1, 2, 5, 10, 20, 30, 60]
)

validation_duration_histogram = Histogram(
    'validation_duration_seconds',
    'Time spent on contract validation',
    buckets=[0.5, 1, 2, 5, 10, 20]
)

review_duration_histogram = Histogram(
    'review_duration_seconds',
    'Time spent in human review',
    buckets=[60, 300, 600, 1800, 3600, 7200]  # 1min to 2hrs
)

# Gauges for current state
queue_depth_gauge = Gauge(
    'queue_depth',
    'Current number of invoices in queue by status',
    ['status']
)

assigned_invoices_gauge = Gauge(
    'assigned_invoices',
    'Current number of assigned invoices by role',
    ['role']
)


def get_metrics() -> bytes:
    """
    Generate Prometheus metrics in text format.
    
    Returns:
        Metrics in Prometheus exposition format
    """
    return generate_latest()


def get_metrics_content_type() -> str:
    """
    Get the content type for Prometheus metrics.
    
    Returns:
        Content-Type header value
    """
    return CONTENT_TYPE_LATEST
