# utils/logging_setup.py
import logging, os
from pathlib import Path
from config import LOG_DIR

def setup_logger(name: str = "ibsignals"):
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers: return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh = logging.FileHandler(os.path.join(LOG_DIR, "run.log"))
    fh.setFormatter(fmt); logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt); logger.addHandler(sh)
    return logger
