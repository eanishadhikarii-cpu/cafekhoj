import logging
from django.core.management.base import BaseCommand
from business.entitlements import process_subscriptions_lifecycle

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Idempotently processes CafeKhoj subscription expirations, Free Explorer restorations, "
        "scheduled cancellations, and 7/3/1-day expiry notifications."
    )

    def handle(self, *args, **options):
        summary = process_subscriptions_lifecycle()
        logger.info("process_subscriptions completed: %s", summary)
        self.stdout.write(
            self.style.SUCCESS(
                f"Processed subscriptions at {summary['processed_at']}: "
                f"expired={summary['expired_count']}, "
                f"restored_free={summary['restored_free_count']}, "
                f"notifications={summary['notifications_created']}, "
                f"emails_retried={summary['emails_retried']}"
            )
        )
