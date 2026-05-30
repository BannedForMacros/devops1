"""Carga y validacion de config.yaml + variables de entorno (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv


@dataclass
class TelegramConfig:
    enabled: bool
    bot_token: Optional[str]
    chat_id: Optional[str]


@dataclass
class ProjectConfig:
    name: str
    db: str
    db_user: str
    uploads_path: str


@dataclass
class VpsConfig:
    name: str
    host: str
    user: str
    port: int
    projects: list[ProjectConfig]


@dataclass
class GlobalConfig:
    local_root: Path
    retention_days: int
    ssh_key: Path
    ssh_timeout: int


@dataclass
class AppConfig:
    global_: GlobalConfig
    telegram: TelegramConfig
    vps: list[VpsConfig]

    def find_project(self, project_name: str):
        for vps in self.vps:
            for proj in vps.projects:
                if proj.name == project_name:
                    return vps, proj
        return None

    def find_vps(self, vps_name: str):
        for vps in self.vps:
            if vps.name == vps_name:
                return vps
        return None


def load_config(config_path: Path, env_path: Optional[Path] = None) -> AppConfig:
    if not config_path.exists():
        raise FileNotFoundError(
            f"No existe {config_path}. Copia config.yaml.example a config.yaml y editalo."
        )

    if env_path and env_path.exists():
        load_dotenv(env_path)

    with config_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    g = raw.get("global") or {}
    if not g.get("local_root"):
        raise ValueError("Falta global.local_root en config.yaml")
    if not g.get("ssh_key"):
        raise ValueError("Falta global.ssh_key en config.yaml")

    global_cfg = GlobalConfig(
        local_root=Path(g["local_root"]),
        retention_days=int(g.get("retention_days", 7)),
        ssh_key=Path(os.path.expanduser(g["ssh_key"])),
        ssh_timeout=int(g.get("ssh_timeout", 3600)),
    )

    if not global_cfg.ssh_key.exists():
        raise FileNotFoundError(
            f"La llave SSH no existe: {global_cfg.ssh_key}"
        )

    t = raw.get("telegram") or {}
    telegram_cfg = TelegramConfig(
        enabled=bool(t.get("enabled", False)),
        bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
    )

    vps_list: list[VpsConfig] = []
    seen_project_names: set[str] = set()
    seen_vps_names: set[str] = set()

    for v in raw.get("vps", []) or []:
        if not v.get("name") or not v.get("host"):
            raise ValueError("Cada VPS debe tener al menos name y host")
        if v["name"] in seen_vps_names:
            raise ValueError(f"Nombre de VPS duplicado: {v['name']}")
        seen_vps_names.add(v["name"])

        projects = []
        for p in v.get("projects", []) or []:
            if not p.get("name") or not p.get("db") or not p.get("uploads_path"):
                raise ValueError(
                    f"Proyecto incompleto en VPS '{v['name']}': "
                    "se requieren name, db, uploads_path"
                )
            if p["name"] in seen_project_names:
                raise ValueError(
                    f"Nombre de proyecto duplicado: {p['name']}. "
                    "Usa nombres unicos a traves de todos los VPS."
                )
            seen_project_names.add(p["name"])
            projects.append(ProjectConfig(
                name=p["name"],
                db=p["db"],
                db_user=p.get("db_user", "postgres"),
                uploads_path=p["uploads_path"],
            ))

        vps_list.append(VpsConfig(
            name=v["name"],
            host=v["host"],
            user=v.get("user", "root"),
            port=int(v.get("port", 22)),
            projects=projects,
        ))

    if not vps_list:
        raise ValueError("Debes definir al menos un VPS con un proyecto en config.yaml")

    return AppConfig(global_=global_cfg, telegram=telegram_cfg, vps=vps_list)


def save_config(cfg: AppConfig, config_path: Path) -> None:
    """Serializa la AppConfig a YAML y la escribe a disco.
    Nota: comentarios del YAML original se pierden (PyYAML no los preserva).
    """
    data = {
        "global": {
            "local_root": str(cfg.global_.local_root).replace("\\", "/"),
            "retention_days": cfg.global_.retention_days,
            "ssh_key": str(cfg.global_.ssh_key).replace("\\", "/"),
            "ssh_timeout": cfg.global_.ssh_timeout,
        },
        "telegram": {
            "enabled": cfg.telegram.enabled,
        },
        "vps": [
            {
                "name": vps.name,
                "host": vps.host,
                "user": vps.user,
                "port": vps.port,
                "projects": [
                    {
                        "name": p.name,
                        "db": p.db,
                        "db_user": p.db_user,
                        "uploads_path": p.uploads_path,
                    }
                    for p in vps.projects
                ],
            }
            for vps in cfg.vps
        ],
    }
    with config_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True, indent=2)


def save_env(env_path: Path, bot_token: Optional[str], chat_id: Optional[str]) -> None:
    """Actualiza/crea .env preservando las demas variables existentes."""
    lines: list[str] = []
    if env_path.exists():
        with env_path.open("r", encoding="utf-8") as f:
            lines = f.readlines()

    keep: list[str] = []
    for line in lines:
        s = line.strip()
        if s.startswith("TELEGRAM_BOT_TOKEN=") or s.startswith("TELEGRAM_CHAT_ID="):
            continue
        keep.append(line)

    if keep and not keep[-1].endswith("\n"):
        keep[-1] = keep[-1] + "\n"

    keep.append(f"TELEGRAM_BOT_TOKEN={bot_token or ''}\n")
    keep.append(f"TELEGRAM_CHAT_ID={chat_id or ''}\n")

    with env_path.open("w", encoding="utf-8") as f:
        f.writelines(keep)
