import logging
from pathlib import Path


def get_logger(path: str | Path | None = None) -> logging.Logger:
    """The ``tuities`` logger; writes to ``path`` if given (once), otherwise stays silent."""
    logger = logging.getLogger("tuities")
    logger.setLevel(logging.INFO)
    if path is not None and not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
    return logger
