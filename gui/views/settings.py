"""Settings globales + configuracion de Telegram."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import customtkinter as ctk

from gui import theme
from gui.widgets.dialogs import Toast, error, info
from gui.workers import run_in_thread
from lib.config import (AppConfig, GlobalConfig, TelegramConfig, load_config,
                        save_config, save_env)
from lib.notifier import TelegramNotifier


class SettingsView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(self, text="Settings", font=theme.title_font()).grid(
            row=0, column=0, sticky="w", padx=20, pady=(20, 6)
        )

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=14, pady=(6, 14))
        self.scroll.grid_columnconfigure(0, weight=1)

        self._build_global_section()
        self._build_telegram_section()
        self._build_paths_section()

    def on_show(self):
        self._load_values_from_cfg()

    # --- Sections ---
    def _build_global_section(self):
        sec = self._section("Global")
        self.e_local_root = self._field(sec, "Carpeta local de backups", row=1)
        self.e_retention = self._field(sec, "Retencion (dias)", row=3)
        self.e_ssh_key = self._field(sec, "Ruta llave SSH privada", row=5)
        self.e_ssh_timeout = self._field(sec, "SSH timeout (segundos)", row=7)

        save_btn = ctk.CTkButton(
            sec, text="Guardar Global", width=180,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            command=self._save_global,
        )
        save_btn.grid(row=99, column=0, sticky="w", padx=14, pady=(10, 14))

    def _build_telegram_section(self):
        sec = self._section("Telegram")
        self.var_tg_enabled = ctk.BooleanVar(value=False)
        self.cb_tg = ctk.CTkCheckBox(
            sec, text="Notificaciones por Telegram habilitadas",
            variable=self.var_tg_enabled,
        )
        self.cb_tg.grid(row=1, column=0, sticky="w", padx=14, pady=8)

        self.e_tg_token = self._field(sec, "Bot token (de BotFather)", row=3)
        self.e_tg_token.configure(show="*")
        self.e_tg_chat = self._field(sec, "Chat ID (de @userinfobot)", row=5)

        btns = ctk.CTkFrame(sec, fg_color="transparent")
        btns.grid(row=99, column=0, sticky="w", padx=14, pady=(8, 14))
        ctk.CTkButton(
            btns, text="Guardar Telegram", width=180,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            command=self._save_telegram,
        ).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            btns, text="Enviar mensaje de prueba", width=200,
            fg_color=theme.SUCCESS, hover_color="#15803d",
            command=self._test_telegram,
        ).grid(row=0, column=1)

    def _build_paths_section(self):
        sec = self._section("Archivos")
        ctk.CTkLabel(
            sec, text=f"config.yaml: {self.app.config_path}",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w", justify="left",
        ).grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 2))
        ctk.CTkLabel(
            sec, text=f".env:        {self.app.env_path}",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w", justify="left",
        ).grid(row=2, column=0, sticky="ew", padx=14, pady=2)
        ctk.CTkLabel(
            sec, text=f"log:         {self.app.log_file}",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w", justify="left",
        ).grid(row=3, column=0, sticky="ew", padx=14, pady=2)

        ctk.CTkButton(
            sec, text="Abrir carpeta del proyecto", width=240,
            command=lambda: self._open_explorer(self.app.app_dir),
        ).grid(row=4, column=0, sticky="w", padx=14, pady=(10, 14))

    def _section(self, title: str) -> ctk.CTkFrame:
        f = ctk.CTkFrame(self.scroll, corner_radius=10, border_width=1)
        f.grid(sticky="ew", padx=4, pady=8)
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=title, font=theme.subtitle_font(), anchor="w").grid(
            row=0, column=0, sticky="w", padx=14, pady=(12, 4)
        )
        return f

    def _field(self, parent, label: str, row: int) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, font=theme.font(12), anchor="w").grid(
            row=row, column=0, sticky="ew", padx=14, pady=(6, 0)
        )
        e = ctk.CTkEntry(parent, height=32)
        e.grid(row=row + 1, column=0, sticky="ew", padx=14)
        return e

    # --- Load / Save ---
    def _load_values_from_cfg(self):
        cfg = self.app.cfg
        for entry in (self.e_local_root, self.e_retention, self.e_ssh_key,
                      self.e_ssh_timeout, self.e_tg_token, self.e_tg_chat):
            entry.delete(0, "end")
        if not cfg:
            return
        self.e_local_root.insert(0, str(cfg.global_.local_root))
        self.e_retention.insert(0, str(cfg.global_.retention_days))
        self.e_ssh_key.insert(0, str(cfg.global_.ssh_key))
        self.e_ssh_timeout.insert(0, str(cfg.global_.ssh_timeout))
        self.var_tg_enabled.set(cfg.telegram.enabled)
        self.e_tg_token.insert(0, cfg.telegram.bot_token or "")
        self.e_tg_chat.insert(0, cfg.telegram.chat_id or "")

    def _save_global(self):
        if not self.app.cfg:
            error("Sin config", "No hay config.yaml cargado, no se puede guardar.")
            return
        try:
            self.app.cfg.global_ = GlobalConfig(
                local_root=Path(self.e_local_root.get().strip()),
                retention_days=int(self.e_retention.get().strip() or 7),
                ssh_key=Path(os.path.expanduser(self.e_ssh_key.get().strip())),
                ssh_timeout=int(self.e_ssh_timeout.get().strip() or 3600),
            )
            save_config(self.app.cfg, self.app.config_path)
            self.app.reload_config()
            Toast(self.app, "Config global guardada", color=theme.SUCCESS)
        except Exception as e:
            error("Error guardando", str(e))

    def _save_telegram(self):
        if not self.app.cfg:
            error("Sin config", "No hay config.yaml cargado, no se puede guardar.")
            return
        try:
            self.app.cfg.telegram = TelegramConfig(
                enabled=self.var_tg_enabled.get(),
                bot_token=self.e_tg_token.get().strip() or None,
                chat_id=self.e_tg_chat.get().strip() or None,
            )
            save_config(self.app.cfg, self.app.config_path)
            save_env(self.app.env_path, self.app.cfg.telegram.bot_token, self.app.cfg.telegram.chat_id)
            self.app.reload_config()
            Toast(self.app, "Telegram guardado", color=theme.SUCCESS)
        except Exception as e:
            error("Error guardando", str(e))

    def _test_telegram(self):
        if not self.app.cfg:
            return
        notifier = TelegramNotifier(
            enabled=True,
            bot_token=self.e_tg_token.get().strip() or None,
            chat_id=self.e_tg_chat.get().strip() or None,
        )
        if not notifier.enabled:
            error("Telegram no configurado", "Necesitas token y chat_id antes de probar.")
            return

        def task():
            return notifier.send("*Test desde GUI*\nSi ves esto, Telegram esta OK.")

        run_in_thread(
            self.app, task,
            on_done=lambda ok: info("Telegram", "Mensaje enviado" if ok else "No se pudo enviar (ver log)"),
            on_error=lambda e: error("Telegram", str(e)),
        )

    def _open_explorer(self, p: Path):
        try:
            subprocess.Popen(["explorer", str(p)])
        except Exception as e:
            error("No pude abrir", str(e))
