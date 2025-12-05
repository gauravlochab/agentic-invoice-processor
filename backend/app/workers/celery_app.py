import os
from celery import Celery
from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "invoice_agent",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.services.ingestion.background_worker",
        # Add other task modules here
    ]
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_concurrency=2,  # Adjust based on resources
    worker_max_tasks_per_child=1000,
)

if __name__ == "__main__":
    celery_app.start()
