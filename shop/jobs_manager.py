# shop/jobs_manager.py

import logging
import random
from datetime import date, timedelta, datetime, time
from apscheduler.schedulers.background import BackgroundScheduler
from django.utils import timezone

from .jobs import send_mailing_message # <-- Изменили импорт

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler(timezone="Europe/Moscow")

# Уникальный ID для нашей задачи-менеджера
MAILING_MANAGER_JOB_ID = 'daily_mailing_manager'

def schedule_mailings_if_needed():
    """
    Эта функция запускается каждый день.
    Она проходит по всем активным рассылкам и решает, нужно ли их сегодня отправлять.
    """
    from .models import SchedulerState, Mailing # Импортируем здесь

    # Получаем все активные рассылки
    active_mailings = Mailing.objects.filter(is_active=True)

    for mailing in active_mailings:
        today = timezone.localdate()
        state_key = f'mailing_{mailing.id}_last_run'
        interval_key = f'mailing_{mailing.id}_next_interval'
        
        state, _ = SchedulerState.objects.get_or_create(
            key=state_key,
            defaults={'value': (today - timedelta(days=99)).isoformat()}
        )
        interval_state, _ = SchedulerState.objects.get_or_create(
            key=interval_key,
            defaults={'value': str(random.randint(mailing.min_days_interval, mailing.max_days_interval))}
        )

        last_run_date = date.fromisoformat(state.value)
        next_interval = int(interval_state.value)

        if today >= last_run_date + timedelta(days=next_interval):
            logger.info(f"It's time to schedule mailing '{mailing.name}' for today.")
            
            # Генерируем случайное время в заданном промежутке
            start_dt = timezone.now().replace(
                hour=mailing.start_time.hour, minute=mailing.start_time.minute, second=0, microsecond=0
            )
            end_dt = timezone.now().replace(
                hour=mailing.end_time.hour, minute=mailing.end_time.minute, second=0, microsecond=0
            )
            
            # Убедимся, что время старта не позже времени конца
            if start_dt >= end_dt:
                logger.warning(f"Start time is after end time for mailing '{mailing.name}'. Skipping.")
                continue

            random_timestamp = random.randint(int(start_dt.timestamp()), int(end_dt.timestamp()))
            run_time = datetime.fromtimestamp(random_timestamp, tz=timezone.get_current_timezone())

            scheduler.add_job(
                send_mailing_message,
                trigger='date',
                run_date=run_time,
                args=[mailing.id], # Передаем ID рассылки в задачу
                id=f"mailing_shot_{mailing.id}_{today.isoformat()}",
                replace_existing=True
            )
            
            state.value = today.isoformat()
            state.save()
            
            new_interval = random.randint(mailing.min_days_interval, mailing.max_days_interval)
            interval_state.value = str(new_interval)
            interval_state.save()
            
            logger.info(f"Mailing '{mailing.name}' scheduled for {run_time}. Next run will be in {new_interval} days.")
        else:
            logger.info(f"Not time for mailing '{mailing.name}' yet. Last run: {last_run_date}, next interval: {next_interval} days.")