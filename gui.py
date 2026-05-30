#!/usr/bin/env python3
"""
gui.py - Entry point de la GUI de VPS Backup Tool.

Uso:
  python gui.py                  # arranque dev
  vps-backup-tool.exe            # arranque empaquetado (PyInstaller)
"""
from __future__ import annotations

import logging
import shutil
import sys
from pathlib import Path


def get_app_dir() -> Path:
    """Carpeta donde viven config.yaml, .env y logs.

    Si estamos empaquetados (.exe), es la carpeta donde esta el .exe.
    Si corremos desde python, es la carpeta del script.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def setup_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )


def bootstrap_config(app_dir: Path) -> None:
    """Si no existe config.yaml, copia el .example al lado.
    Idem para .env. Esto facilita el primer arranque del .exe portable.
    """
    cfg = app_dir / "config.yaml"
    env = app_dir / ".env"

    # Cuando esta empaquetado, los .example viven en sys._MEIPASS
    bundled_dir = Path(getattr(sys, "_MEIPASS", app_dir))

    src_cfg = bundled_dir / "config.yaml.example"
    src_env = bundled_dir / ".env.example"

    if not cfg.exists() and src_cfg.exists():
        try:
            shutil.copy(src_cfg, cfg)
            logging.info("Creado config.yaml inicial a partir de la plantilla")
        except Exception as e:
            logging.error("No pude crear config.yaml: %s", e)

    if not env.exists() and src_env.exists():
        try:
            shutil.copy(src_env, env)
            logging.info("Creado .env inicial a partir de la plantilla")
        except Exception as e:
            logging.error("No pude crear .env: %s", e)


def main() -> int:
    app_dir = get_app_dir()
    setup_logging(app_dir / "logs" / "backup.log")
    bootstrap_config(app_dir)

    # Importamos despues del setup para que el logger funcione desde el inicio
    from gui.app import App

    app = App(app_dir=app_dir)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
