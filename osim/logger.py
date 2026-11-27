"""Central activity logging (file + optional console).

Log location: <project>/outputs/logs/osim.log (override with OSIM_LOG_DIR).
Format:  timestamp | LEVEL | module | message   (parsed by scripts/log_summary.sh)
"""
import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = Path(os.environ.get("OSIM_LOG_DIR", ROOT / "outputs" / "logs"))
LOG_FILE = LOG_DIR / "osim.log"
_configured = False


def _configure():
    global _configured
    if _configured:
        return
    root = logging.getLogger("osim")
    root.setLevel(logging.DEBUG)
    root.propagate = False
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError:  # read-only disk etc. -> never crash because of logging
        root.addHandler(logging.NullHandler())
    _configured = True


def get_logger(module):
    """Return a child logger such as osim.scheduler."""
    _configure()
    return logging.getLogger(f"osim.{module}")
