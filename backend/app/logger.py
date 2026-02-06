import logging
from .storage import LOGS_DIR, ensure_storage


def get_logger() -> logging.Logger:
    ensure_storage()
    logger = logging.getLogger("outreachpal")
    if logger.handlers:
        return logger
    handler = logging.FileHandler(LOGS_DIR / "outreach.log", encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger
