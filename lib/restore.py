"""Restaura un backup a un VPS.

Por seguridad, restaurar a la BD original requiere --force.
Por defecto exige un --target-db distinto para evitar pisar produccion.
"""
from __future__ import annotations

import logging
import subprocess
from posixpath import basename, dirname

from .config import AppConfig

log = logging.getLogger(__name__)


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def restore_project(
    cfg: AppConfig,
    project_name: str,
    date_str: str,
    target_db: str | None = None,
    target_uploads_path: str | None = None,
    skip_db: bool = False,
    skip_uploads: bool = False,
    force: bool = False,
) -> int:
    pair = cfg.find_project(project_name)
    if not pair:
        log.error("Proyecto '%s' no existe en config.yaml", project_name)
        return 2
    vps, project = pair

    project_dir = cfg.global_.local_root / date_str / f"{vps.name}__{project.name}"
    if not project_dir.exists():
        log.error("No existe backup local: %s", project_dir)
        return 2

    db_file = project_dir / "db.dump"
    up_file = project_dir / "uploads.tar.gz"

    ssh_base = [
        "ssh", "-i", str(cfg.global_.ssh_key),
        "-p", str(vps.port),
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=accept-new",
        f"{vps.user}@{vps.host}",
    ]

    # --- DB restore ---
    if not skip_db:
        if not db_file.exists():
            log.error("Falta dump: %s", db_file)
            return 3
        db_name = target_db or project.db
        if db_name == project.db and not force:
            log.error(
                "Rechazado: restaurar sobre la BD productiva '%s' sin --force. "
                "Usa --target-db OTRA_BD para una prueba segura.",
                db_name,
            )
            return 5

        log.warning("Restaurando BD '%s' en %s (datos previos pueden ser sobreescritos)",
                    db_name, vps.name)
        cmd = ssh_base + [
            f"sudo -n -u {_q(project.db_user)} "
            f"pg_restore --clean --if-exists --no-owner --no-privileges "
            f"-d {_q(db_name)}"
        ]
        with db_file.open("rb") as f:
            proc = subprocess.Popen(cmd, stdin=f, stderr=subprocess.PIPE)
            _, err = proc.communicate()
        if proc.returncode != 0:
            log.error(
                "pg_restore fallo: %s",
                (err or b"").decode("utf-8", "replace").strip(),
            )
            return 4
        log.info("BD restaurada OK -> %s", db_name)

    # --- Uploads restore ---
    if not skip_uploads:
        if not up_file.exists():
            log.error("Falta tar uploads: %s", up_file)
            return 3
        target_path = (target_uploads_path or project.uploads_path).rstrip("/")
        parent = dirname(target_path) or "/"

        if target_path == project.uploads_path and not force:
            log.error(
                "Rechazado: restaurar uploads sobre la ruta productiva '%s' sin --force. "
                "Usa --target-uploads-path /tmp/restore-test para una prueba segura.",
                target_path,
            )
            return 5

        log.warning(
            "Restaurando uploads en %s:%s",
            vps.host, target_path,
        )
        cmd = ssh_base + [
            f"mkdir -p {_q(parent)} && tar -xzf - -C {_q(parent)}"
        ]
        with up_file.open("rb") as f:
            proc = subprocess.Popen(cmd, stdin=f, stderr=subprocess.PIPE)
            _, err = proc.communicate()
        if proc.returncode != 0:
            log.error(
                "tar -xzf fallo: %s",
                (err or b"").decode("utf-8", "replace").strip(),
            )
            return 4
        log.info("Uploads restaurados OK -> %s:%s", vps.host, target_path)

    return 0
