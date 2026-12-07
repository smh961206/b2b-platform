import logging
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("b2b.worker")


def main() -> None:
    logger.info("worker skeleton started; domain dispatcher is installed in the workflow phase")
    while True:
        time.sleep(5)


if __name__ == "__main__":
    main()

