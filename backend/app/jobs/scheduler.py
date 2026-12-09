import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.jobs.daily_scan import run_daily_scan

logger = logging.getLogger(__name__)


async def _run_scheduler() -> None:
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)

    scheduler = AsyncIOScheduler(timezone=settings.timezone)
    scheduler.add_job(
        run_daily_scan,
        trigger=CronTrigger(hour=10, minute=0, timezone=settings.timezone),
        id="creatorpay_daily_scan",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler worker started: daily_scan scheduled at 10:00 %s", settings.APP_TIMEZONE)

    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Scheduler worker stopped")


if __name__ == "__main__":
    asyncio.run(_run_scheduler())
