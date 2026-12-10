from collections.abc import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Settings
from .storage import CHINA

JOB_ID = "daily_job_radar"


class DailyScheduler:
    def __init__(self, callback: Callable[[], Awaitable[None]]):
        self.scheduler = AsyncIOScheduler(timezone=CHINA)
        self.callback = callback

    def start(self, settings: Settings) -> None:
        self.scheduler.start()
        self.update(settings)

    def update(self, settings: Settings) -> None:
        if settings.schedule_enabled:
            hour, minute = map(int, settings.schedule_time.split(":"))
            self.scheduler.add_job(
                self.callback,
                CronTrigger(hour=hour, minute=minute, timezone=CHINA),
                id=JOB_ID,
                replace_existing=True,
                coalesce=True,
                max_instances=1,
                misfire_grace_time=300,
            )
        elif self.scheduler.get_job(JOB_ID) is not None:
            self.scheduler.remove_job(JOB_ID)

    def next_run_time(self) -> str | None:
        job = self.scheduler.get_job(JOB_ID)
        if job and job.next_run_time:
            return job.next_run_time.astimezone(CHINA).strftime("%Y-%m-%d %H:%M:%S")
        return None

    def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)
