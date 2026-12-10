import asyncio
import logging

from app.auth.service import delete_expired_sessions
from app.core.db import SessionLocal

logger = logging.getLogger(__name__)

CLEANUP_INTERVAL_SECONDS = 60 * 60


async def run_expired_sessions_cleanup() -> None:
    while True:
        try:
            async with SessionLocal() as db:
                delete_count = await delete_expired_sessions(db)
            if delete_count:
                logger.info("Deleted %d expired sessions", delete_count)
        except Exception:
            logger.exception("Expired sessions cleanup failed")

        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
