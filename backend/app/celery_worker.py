from app.workers.celery_app import celery_app
from app.services.ingestion.background_worker import get_email_worker

# Ensure tasks are registered
# Import other tasks here if needed

if __name__ == "__main__":
    celery_app.start()
