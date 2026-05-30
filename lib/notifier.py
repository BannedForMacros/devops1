"""Cliente Telegram para notificaciones de backup."""
from __future__ import annotations

import logging
from typing import Optional

import requests

log = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, enabled: bool, bot_token: Optional[str], chat_id: Optional[str]):
        self.enabled = bool(enabled and bot_token and chat_id)
        self.bot_token = bot_token
        self.chat_id = chat_id
        if enabled and not self.enabled:
            log.warning(
                "Telegram habilitado en config pero falta TELEGRAM_BOT_TOKEN/CHAT_ID en .env"
            )

    def send(self, text: str, parse_mode: str = "Markdown") -> bool:
        if not self.enabled:
            return False
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        try:
            r = requests.post(
                url,
                json={"chat_id": self.chat_id, "text": text, "parse_mode": parse_mode},
                timeout=15,
            )
            r.raise_for_status()
            return True
        except Exception as e:
            log.error("Fallo enviando Telegram: %s", e)
            return False

    def send_summary(self, results: list[dict], total_seconds: float) -> bool:
        ok = [r for r in results if r["status"] == "ok"]
        ko = [r for r in results if r["status"] not in ("ok", "dry-run")]
        total_bytes = sum(r.get("total_bytes", 0) for r in ok)
        total_mb = total_bytes / (1024 * 1024)

        ok_lines = "\n".join(
            f"  - `{r['vps']}/{r['project']}`: {r.get('total_bytes', 0) / 1024 / 1024:.1f} MB"
            for r in ok
        ) or "  (ninguno)"

        if not ko:
            text = (
                f"*Backup nocturno OK*\n"
                f"Proyectos OK: {len(ok)}\n"
                f"Tamano total: {total_mb:.1f} MB\n"
                f"Duracion: {total_seconds:.0f}s\n\n"
                f"{ok_lines}"
            )
        else:
            ko_lines = "\n".join(
                f"  - `{r['vps']}/{r['project']}`: {r.get('error', 'fallo')}"
                for r in ko
            )
            text = (
                f"*Backup con fallos*\n"
                f"OK: {len(ok)} | Errores: {len(ko)}\n\n"
                f"*Fallos:*\n{ko_lines}\n\n"
                f"*Correctos:*\n{ok_lines}"
            )
        return self.send(text)
