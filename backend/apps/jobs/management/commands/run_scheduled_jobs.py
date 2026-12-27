"""Run BloodBridge scheduled jobs: 24h lapse, 42d expiry, 56d donor reminder log."""

from django.core.management.base import BaseCommand

from apps.jobs.services import run_donor_reminders_job, run_lapse_and_expiry_job


class Command(BaseCommand):
    help = "Run lapse, expiry, and donor reminder log jobs (executed every 5 minutes by cron)."

    def handle(self, *args, **options):
        lapse_summary = run_lapse_and_expiry_job()
        reminder_summary = run_donor_reminders_job()
        self.stdout.write(
            self.style.SUCCESS(
                f"Jobs completed: lapsed={lapse_summary['lapsed']}, "
                f"expired={lapse_summary['expired']}, "
                f"reminders_logged={reminder_summary['reminders_logged']}"
            )
        )
