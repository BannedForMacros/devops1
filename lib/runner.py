"""Ejecuta backups de un proyecto: pg_dump y tar de uploads via SSH streaming.

Diseno clave: la salida del comando remoto (pg_dump / tar) se redirige
directamente a un archivo local. No se almacena nada intermedio en el VPS.
"""
from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path
from posixpath import basename, dirname

from .config import GlobalConfig, ProjectConfig, VpsConfig

log = logging.getLogger(__name__)


def _ssh_base(global_cfg: GlobalConfig, vps: VpsConfig) -> list[str]:
    return [
        "ssh",
        "-i", str(global_cfg.ssh_key),
        "-p", str(vps.port),
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=30",
        "-o", "ServerAliveInterval=30",
        f"{vps.user}@{vps.host}",
    ]


def _shell_quote(s: str) -> str:
    """Single-quote string for safe inclusion in a bash command."""
    return "'" + s.replace("'", "'\\''") + "'"


def _stream_remote_to_file(
    ssh_cmd: list[str], remote_cmd: str, dest_file: Path, timeout: int
) -> int:
    """Ejecuta SSH con el comando remoto y vuelca stdout al archivo destino.
    Retorna bytes escritos. Lanza CalledProcessError si falla."""
    full_cmd = ssh_cmd + [remote_cmd]

    with dest_file.open("wb") as out:
        proc = subprocess.Popen(full_cmd, stdout=out, stderr=subprocess.PIPE)
        try:
            _, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise

    if proc.returncode != 0:
        err = (stderr or b"").decode("utf-8", errors="replace").strip()
        # Quedarnos con la ultima linea util del error
        last_line = err.splitlines()[-1] if err else f"exit {proc.returncode}"
        raise subprocess.CalledProcessError(
            proc.returncode,
            ssh_cmd + ["<remote>"],
            output=None,
            stderr=last_line,
        )

    return dest_file.stat().st_size


def backup_project(
    global_cfg: GlobalConfig,
    vps: VpsConfig,
    project: ProjectConfig,
    date_str: str,
    dry_run: bool = False,
) -> dict:
    """Ejecuta el backup completo de un proyecto. Retorna resumen dict."""
    started = time.time()
    project_dir = global_cfg.local_root / date_str / f"{vps.name}__{project.name}"
    db_file = project_dir / "db.dump"
    uploads_file = project_dir / "uploads.tar.gz"
    meta_file = project_dir / "meta.txt"

    result: dict = {
        "vps": vps.name,
        "project": project.name,
        "status": "pending",
        "db_bytes": 0,
        "uploads_bytes": 0,
        "total_bytes": 0,
        "duration_s": 0.0,
    }

    if dry_run:
        log.info("[DRY-RUN] %s/%s -> %s", vps.name, project.name, project_dir)
        result["status"] = "dry-run"
        return result

    try:
        project_dir.mkdir(parents=True, exist_ok=True)
        ssh = _ssh_base(global_cfg, vps)

        # --- 1. pg_dump remoto (peer auth via sudo -u postgres) ---
        log.info("[%s/%s] pg_dump -> %s", vps.name, project.name, db_file.name)
        db_remote_cmd = (
            f"sudo -n -u {_shell_quote(project.db_user)} "
            f"pg_dump -Fc {_shell_quote(project.db)}"
        )
        db_bytes = _stream_remote_to_file(
            ssh, db_remote_cmd, db_file, global_cfg.ssh_timeout
        )
        result["db_bytes"] = db_bytes
        log.info(
            "[%s/%s] BD OK (%.2f MB)",
            vps.name, project.name, db_bytes / 1024 / 1024,
        )

        # --- 2. uploads (tar -czf - streaming) ---
        uploads_path = project.uploads_path.rstrip("/")
        parent = dirname(uploads_path) or "/"
        base = basename(uploads_path)
        if not base:
            raise ValueError(f"uploads_path invalido: {project.uploads_path}")

        log.info(
            "[%s/%s] tar uploads %s -> %s",
            vps.name, project.name, uploads_path, uploads_file.name,
        )
        tar_remote_cmd = (
            f"tar -czf - -C {_shell_quote(parent)} {_shell_quote(base)}"
        )
        up_bytes = _stream_remote_to_file(
            ssh, tar_remote_cmd, uploads_file, global_cfg.ssh_timeout
        )
        result["uploads_bytes"] = up_bytes
        log.info(
            "[%s/%s] Uploads OK (%.2f MB)",
            vps.name, project.name, up_bytes / 1024 / 1024,
        )

        # --- 3. metadata ---
        meta_file.write_text(
            f"vps={vps.name}\n"
            f"host={vps.host}\n"
            f"project={project.name}\n"
            f"db={project.db}\n"
            f"db_user={project.db_user}\n"
            f"uploads_path={project.uploads_path}\n"
            f"date={date_str}\n"
            f"db_bytes={db_bytes}\n"
            f"uploads_bytes={up_bytes}\n",
            encoding="utf-8",
        )

        result["total_bytes"] = db_bytes + up_bytes
        result["status"] = "ok"

    except subprocess.CalledProcessError as e:
        msg = (e.stderr or f"exit {e.returncode}").strip()
        result["status"] = "error"
        result["error"] = msg[:300]
        log.error("[%s/%s] FALLO: %s", vps.name, project.name, msg)
    except subprocess.TimeoutExpired:
        result["status"] = "error"
        result["error"] = f"timeout (>{global_cfg.ssh_timeout}s)"
        log.error("[%s/%s] timeout", vps.name, project.name)
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)[:300]
        log.error("[%s/%s] FALLO: %s", vps.name, project.name, e)
    finally:
        result["duration_s"] = round(time.time() - started, 2)

    return result
