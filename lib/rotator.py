"""Rotacion de backups locales por dias de retencion."""
from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def rotate(local_root: Path, retention_days: int) -> int:
    """Borra carpetas YYYY-MM-DD bajo local_root con fecha mas vieja que retention_days.
    Retorna el numero de carpetas borradas."""
    if not local_root.exists():
        return 0

    cutoff = (datetime.now() - timedelta(days=retention_days)).date()
    removed = 0
    for child in local_root.iterdir():
        if not child.is_dir() or not _DATE_RE.match(child.name):
            continue
        try:
            folder_date = datetime.strptime(child.name, "%Y-%m-%d").date()
        except ValueError:
            continue
        if folder_date < cutoff:
            log.info("Rotacion: eliminando %s", child)
            shutil.rmtree(child, ignore_errors=True)
            removed += 1
    return removed
