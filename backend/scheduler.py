import os
from collections.abc import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Settings
from .storage import CHINA

JOB_ID = "daily_job_radar"
SESSION_JOB_ID = "weekly_session_check"
DEFAULT_WEEKDAY = "mon"
DEFAULT_TIME = "09:00"


def session_check_schedule() -> tuple[str, int, int]:
    """周检时间：BOSS_SESSION_CHECK_WEEKDAY + BOSS_SESSION_CHECK_TIME，非法值回退周一。"""
    weekday = (os.getenv("BOSS_SESSION_CHECK_WEEKDAY") or DEFAULT_WEEKDAY).strip().lower()
    raw = (os.getenv("BOSS_SESSION_CHECK_TIME") or DEFAULT_TIME).strip()
    try:
        hour_text, minute_text = raw.split(":")
        hour, minute = int(hour_text), int(minute_text)
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(raw)
    except (ValueError, AttributeError):
        weekday, hour, minute = DEFAULT_WEEKDAY, 9, 0
    return weekday, hour, minute


class DailyScheduler:
    def __init__(
        self,
        callback: Callable[[], Awaitable[None]],
        session_callback: Callable[[], Awaitable[None]] | None = None,
    ):
        self.scheduler = AsyncIOScheduler(timezone=CHINA)
        self.callback = callback
        self.session_callback = session_callback

    def start(self, settings: Settings) -> None:
        self.scheduler.start()
        self.update(settings)
        self.schedule_session_check()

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

    def schedule_session_check(self) -> None:
        """登录态周检独立于采集开关：关掉定时采集也仍然需要知道登录是否失效。"""
        if self.session_callback is None:
            return
        weekday, hour, minute = session_check_schedule()
        self.scheduler.add_job(
            self.session_callback,
            CronTrigger(day_of_week=weekday, hour=hour, minute=minute, timezone=CHINA),
            id=SESSION_JOB_ID,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
            misfire_grace_time=3600,
        )

    def next_run_time(self) -> str | None:
        return self._next(JOB_ID)

    def next_session_run_time(self) -> str | None:
        return self._next(SESSION_JOB_ID)

    def _next(self, job_id: str) -> str | None:
        job = self.scheduler.get_job(job_id)
        if job and job.next_run_time:
            return job.next_run_time.astimezone(CHINA).strftime("%Y-%m-%d %H:%M:%S")
        return None

    def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)
