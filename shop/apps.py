
from django.apps import AppConfig


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'

    def ready(self):
        # Замените старый код на этот
        from .jobs_manager import scheduler, schedule_mailings_if_needed, MAILING_MANAGER_JOB_ID
        
        if not scheduler.running:
            scheduler.start()
            print("Scheduler started...")

        if scheduler.get_job(MAILING_MANAGER_JOB_ID):
            scheduler.remove_job(MAILING_MANAGER_JOB_ID)

        scheduler.add_job(
            schedule_mailings_if_needed,
            trigger='cron',
            hour='1',
            minute='5',
            id=MAILING_MANAGER_JOB_ID,
            replace_existing=True,
        )
        print(f"Job '{MAILING_MANAGER_JOB_ID}' scheduled to run daily at 01:05.")