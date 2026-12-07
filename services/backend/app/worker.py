import logging
import sys
import time

import app.domain.models  # noqa: F401
from app.core.database import SessionLocal
from app.services.event_worker import dispatch_outbox_batch

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("b2b.worker")


def main() -> None:
    once = "--once" in sys.argv
    logger.info("outbox worker started mode=%s", "once" if once else "continuous")
    while True:
        with SessionLocal() as db:
            processed = dispatch_outbox_batch(db)
            if processed:
                logger.info("processed %s outbox events", processed)
        if once:
            return
        time.sleep(2)


if __name__ == "__main__":
    main()
