#!/usr/bin/env python3
"""
backup.py - Orquestador de backups VPS PostgreSQL (multi-VPS, multi-proyecto).

Uso:
  python backup.py run                                   # backup de todo
  python backup.py run --vps vps-principal               # filtra por VPS
  python backup.py run --project gestvenin               # filtra por proyecto
  python backup.py run --dry-run                         # sin ejecutar
  python backup.py list                                  # muestra config cargada
  python backup.py status                                # ultimo backup por proyecto
  python backup.py restore --project X --date YYYY-MM-DD --target-db nombre_test
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import date
from pathlib import Path

from lib.config import load_config
from lib.notifier import TelegramNotifier
from lib.restore import restore_project
from lib.rotator import rotate
from lib.runner import backup_project

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.yaml"
ENV_PATH = HERE / ".env"
LOG_DIR = HERE / "logs"


def setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_DIR / "backup.log", encoding="utf-8"),
        ],
    )


def _human(b: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f}{unit}"
        b /= 1024
    return f"{b:.1f}TB"


def cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config(CONFIG_PATH, ENV_PATH)
    log = logging.getLogger("run")
    notifier = TelegramNotifier(
        cfg.telegram.enabled, cfg.telegram.bot_token, cfg.telegram.chat_id
    )

    date_str = date.today().strftime("%Y-%m-%d")
    log.info("===== Backup %s%s =====", date_str, " (DRY-RUN)" if args.dry_run else "")

    started = time.time()
    results: list[dict] = []

    for vps in cfg.vps:
        if args.vps and vps.name != args.vps:
            continue
        for project in vps.projects:
            if args.project and project.name != args.project:
                continue
            result = backup_project(
                cfg.global_, vps, project, date_str, dry_run=args.dry_run
            )
            results.append(result)

    if not results:
        log.error("Ningun proyecto coincide con los filtros dados")
        return 2

    if not args.dry_run:
        removed = rotate(cfg.global_.local_root, cfg.global_.retention_days)
        if removed:
            log.info("Rotacion: %d carpeta(s) antigua(s) eliminada(s)", removed)

    total = time.time() - started
    ok = [r for r in results if r["status"] == "ok"]
    ko = [r for r in results if r["status"] not in ("ok", "dry-run")]
    log.info("===== Fin: %d OK, %d errores en %.1fs =====", len(ok), len(ko), total)

    if not args.dry_run:
        notifier.send_summary(results, total)

    return 0 if not ko else 1


def cmd_list(args: argparse.Namespace) -> int:
    cfg = load_config(CONFIG_PATH, ENV_PATH)
    print(f"Config: {CONFIG_PATH}")
    print(f"Local root:     {cfg.global_.local_root}")
    print(f"Retencion:      {cfg.global_.retention_days} dias")
    print(f"SSH key:        {cfg.global_.ssh_key}")
    print(f"SSH timeout:    {cfg.global_.ssh_timeout}s")
    telegram_state = (
        "habilitado" if cfg.telegram.enabled and cfg.telegram.bot_token else "deshabilitado"
    )
    print(f"Telegram:       {telegram_state}")
    print()
    print("VPS y proyectos:")
    for vps in cfg.vps:
        print(f"  [{vps.name}]  {vps.user}@{vps.host}:{vps.port}")
        for p in vps.projects:
            print(f"     - {p.name}")
            print(f"         db:           {p.db} (user {p.db_user})")
            print(f"         uploads_path: {p.uploads_path}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(CONFIG_PATH, ENV_PATH)
    root = cfg.global_.local_root
    if not root.exists():
        print("Sin backups todavia. Carpeta local no existe:", root)
        return 0

    folders = sorted(
        [p for p in root.iterdir() if p.is_dir() and len(p.name) == 10],
        reverse=True,
    )

    print(f"{'PROYECTO':<40} {'ULTIMO':<12} {'BD':<10} {'UPLOADS':<10}")
    print("-" * 75)
    for vps in cfg.vps:
        for p in vps.projects:
            full = f"{vps.name}/{p.name}"
            last_date = "-"
            db_size = "-"
            up_size = "-"
            for f in folders:
                proj_dir = f / f"{vps.name}__{p.name}"
                if proj_dir.exists():
                    last_date = f.name
                    db = proj_dir / "db.dump"
                    up = proj_dir / "uploads.tar.gz"
                    if db.exists():
                        db_size = _human(db.stat().st_size)
                    if up.exists():
                        up_size = _human(up.stat().st_size)
                    break
            print(f"{full:<40} {last_date:<12} {db_size:<10} {up_size:<10}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    cfg = load_config(CONFIG_PATH, ENV_PATH)
    return restore_project(
        cfg,
        project_name=args.project,
        date_str=args.date,
        target_db=args.target_db,
        target_uploads_path=args.target_uploads_path,
        skip_db=args.skip_db,
        skip_uploads=args.skip_uploads,
        force=args.force,
    )


def cmd_test_telegram(args: argparse.Namespace) -> int:
    cfg = load_config(CONFIG_PATH, ENV_PATH)
    n = TelegramNotifier(
        cfg.telegram.enabled, cfg.telegram.bot_token, cfg.telegram.chat_id
    )
    if not n.enabled:
        print("Telegram esta deshabilitado o falta token/chat_id. Revisa config.yaml y .env.")
        return 1
    ok = n.send("*Test de notificacion*\nSi ves este mensaje, Telegram esta OK.")
    print("Enviado" if ok else "Fallo")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Orquestador de backups VPS PostgreSQL")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Ejecuta backups")
    p_run.add_argument("--vps", help="Solo este VPS (por name)")
    p_run.add_argument("--project", help="Solo este proyecto (por name)")
    p_run.add_argument("--dry-run", action="store_true", help="No hace nada, solo muestra")
    p_run.set_defaults(func=cmd_run)

    p_list = sub.add_parser("list", help="Muestra config cargada")
    p_list.set_defaults(func=cmd_list)

    p_st = sub.add_parser("status", help="Ultimo backup de cada proyecto")
    p_st.set_defaults(func=cmd_status)

    p_res = sub.add_parser("restore", help="Restaura un backup local hacia el VPS")
    p_res.add_argument("--project", required=True)
    p_res.add_argument("--date", required=True, help="Fecha del backup (YYYY-MM-DD)")
    p_res.add_argument("--target-db", help="Restaurar a esta BD (recomendado para pruebas)")
    p_res.add_argument("--target-uploads-path", help="Restaurar uploads en otra ruta")
    p_res.add_argument("--skip-db", action="store_true")
    p_res.add_argument("--skip-uploads", action="store_true")
    p_res.add_argument(
        "--force", action="store_true",
        help="Permite restaurar sobre la BD/ruta productiva (peligroso)",
    )
    p_res.set_defaults(func=cmd_restore)

    p_tg = sub.add_parser("test-telegram", help="Envia un mensaje de prueba")
    p_tg.set_defaults(func=cmd_test_telegram)

    args = parser.parse_args()
    setup_logging()
    try:
        return args.func(args)
    except FileNotFoundError as e:
        logging.error("%s", e)
        return 2
    except ValueError as e:
        logging.error("Config invalida: %s", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
