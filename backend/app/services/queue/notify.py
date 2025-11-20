"""
Notification service for email/Slack (stub implementation for Phase 8).
"""
from typing import List, Optional
import uuid

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class NotificationService:
    """
    Send notifications to reviewers.
    Stub implementation for MVP - logs notifications instead of actually sending.
    Production: Integrate with Mailpit/SMTP for email, Slack webhooks for chat.
    """
    
    def __init__(self, smtp_host: str = None, slack_webhook: str = None):
        """
        Initialize notification service.
        
        Args:
            smtp_host: SMTP server host (e.g., localhost:1025 for Mailpit)
            slack_webhook: Slack webhook URL for notifications
        """
        self.smtp_host = smtp_host
        self.slack_webhook = slack_webhook
        self.enabled = settings.enable_notifications
        
        logger.info("notification_service_initialized",
                   enabled=self.enabled,
                   smtp_host=smtp_host)
    
    def notify_new_invoice(
        self, 
        invoice_id: uuid.UUID, 
        stage: str, 
        reviewer_emails: Optional[List[str]] = None
    ):
        """
        Notify reviewers about new invoice ready for review.
        
        Args:
            invoice_id: Invoice ID
            stage: Review stage (accuracy, compliance, senior)
            reviewer_emails: List of reviewer email addresses
        """
        if not self.enabled:
            return
        
        message = f"New invoice {invoice_id} ready for {stage} review"
        
        logger.info("notification_sent",
                   type="new_invoice",
                   invoice_id=str(invoice_id),
                   stage=stage,
                   recipients=reviewer_emails or [])
        
        # Stub: Log instead of actually sending
        # Production: Send email via SMTP
        print(f"📧 EMAIL: {message} to {reviewer_emails}")
        
        if self.slack_webhook:
            self.send_slack_message(message)
    
    def notify_escalation(
        self, 
        invoice_id: uuid.UUID, 
        reason: str, 
        senior_emails: Optional[List[str]] = None
    ):
        """
        Notify senior reviewers about escalated invoice.
        
        Args:
            invoice_id: Invoice ID
            reason: Escalation reason
            senior_emails: List of senior reviewer emails
        """
        if not self.enabled:
            return
        
        message = f"⚠️ Invoice {invoice_id} escalated for senior review. Reason: {reason}"
        
        logger.info("notification_sent",
                   type="escalation",
                   invoice_id=str(invoice_id),
                   reason=reason,
                   recipients=senior_emails or [])
        
        print(f"📧 EMAIL: {message} to {senior_emails}")
        
        if self.slack_webhook:
            self.send_slack_message(message, urgent=True)
    
    def notify_approved(
        self, 
        invoice_id: uuid.UUID,
        invoice_number: Optional[str] = None,
        stakeholders: Optional[List[str]] = None
    ):
        """
        Notify stakeholders about approved invoice.
        
        Args:
            invoice_id: Invoice ID
            invoice_number: Invoice number for reference
            stakeholders: List of stakeholder emails
        """
        if not self.enabled:
            return
        
        message = f"✅ Invoice {invoice_number or invoice_id} has been approved and exported"
        
        logger.info("notification_sent",
                   type="approved",
                   invoice_id=str(invoice_id),
                   invoice_number=invoice_number,
                   recipients=stakeholders or [])
        
        print(f"📧 EMAIL: {message} to {stakeholders}")
        
        if self.slack_webhook:
            self.send_slack_message(message)
    
    def notify_rejected(
        self, 
        invoice_id: uuid.UUID,
        reason: str,
        stakeholders: Optional[List[str]] = None
    ):
        """
        Notify stakeholders about rejected invoice.
        
        Args:
            invoice_id: Invoice ID
            reason: Rejection reason
            stakeholders: List of stakeholder emails
        """
        if not self.enabled:
            return
        
        message = f"❌ Invoice {invoice_id} rejected. Reason: {reason}"
        
        logger.info("notification_sent",
                   type="rejected",
                   invoice_id=str(invoice_id),
                   reason=reason,
                   recipients=stakeholders or [])
        
        print(f"📧 EMAIL: {message} to {stakeholders}")
    
    def send_slack_message(self, message: str, channel: str = None, urgent: bool = False):
        """
        Send message to Slack via webhook.
        
        Args:
            message: Message to send
            channel: Slack channel (optional, uses webhook default)
            urgent: Whether to mark as urgent
        """
        if not self.slack_webhook:
            logger.debug("slack_webhook_not_configured")
            return
        
        # Stub: Log instead of sending
        logger.info("slack_message_sent",
                   message=message,
                   channel=channel,
                   urgent=urgent)
        
        print(f"💬 SLACK: {message}")
        
        # Production implementation:
        # import requests
        # payload = {"text": message}
        # if channel:
        #     payload["channel"] = channel
        # requests.post(self.slack_webhook, json=payload)


# Singleton instance
notification_service = NotificationService()
