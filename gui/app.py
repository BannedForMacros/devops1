"""Aplicación principal de la GUI."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import customtkinter as ctk

from gui import theme
from gui.views.dashboard import DashboardView
from gui.views.logs import LogsView
from gui.views.projects import ProjectsView
from gui.views.restore import RestoreView
from gui.views.schedule import ScheduleView
from gui.views.settings import SettingsView
from gui.widgets.dialogs import error
from lib.config import AppConfig, load_config

log = logging.getLogger(__name__)


class App(ctk.CTk):
    def __init__(self, app_dir: Path):
        super().__init__()
        self.app_dir = app_dir
        self.config_path = app_dir / "config.yaml"
        self.env_path = app_dir / ".env"
        self.log_file = app_dir / "logs" / "backup.log"

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("VPS Backup Tool")
        self.geometry("1180x760")
        self.minsize(960, 640)

        self.cfg: Optional[AppConfig] = None
        self.load_error: Optional[str] = None
        try:
            self.cfg = load_config(self.config_path, self.env_path)
        except Exception as e:
            self.load_error = str(e)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = self._build_sidebar()
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        self.content = ctk.CTkFrame(self, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.views: dict[str, ctk.CTkFrame] = {}
        for name, cls in [
            ("dashboard", DashboardView),
            ("projects", ProjectsView),
            ("logs", LogsView),
            ("restore", RestoreView),
            ("schedule", ScheduleView),
            ("settings", SettingsView),
        ]:
            view = cls(self.content, app=self)
            view.grid(row=0, column=0, sticky="nsew")
            self.views[name] = view

        if self.load_error:
            error(
                "Error cargando config.yaml",
                f"{self.load_error}\n\nVe a Settings para revisar/crear la config.",
            )
            self.show_view("settings")
        else:
            self.show_view("dashboard")

        self._start_polling()

    def _build_sidebar(self) -> ctk.CTkFrame:
        sb = ctk.CTkFrame(self, width=210, corner_radius=0)
        sb.grid_propagate(False)
        sb.grid_rowconfigure(8, weight=1)

        title = ctk.CTkLabel(sb, text="VPS Backup", font=theme.title_font())
        title.grid(row=0, column=0, padx=20, pady=(22, 24), sticky="w")

        items = [
            ("Dashboard", "dashboard"),
            ("Proyectos", "projects"),
            ("Logs", "logs"),
            ("Restore", "restore"),
            ("Programador", "schedule"),
            ("Settings", "settings"),
        ]
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for i, (label, name) in enumerate(items, start=1):
            btn = ctk.CTkButton(
                sb, text=label, height=38, anchor="w",
                fg_color="transparent", text_color=("gray10", "gray90"),
                hover_color=("gray80", "gray25"), corner_radius=8,
                font=theme.font(13),
                command=lambda n=name: self.show_view(n),
            )
            btn.grid(row=i, column=0, sticky="ew", padx=10, pady=2)
            self.nav_buttons[name] = btn

        footer = ctk.CTkLabel(
            sb, text="v1.0", font=theme.font(10),
            text_color=theme.MUTED_DARK,
        )
        footer.grid(row=9, column=0, sticky="ew", padx=20, pady=10)
        return sb

    def show_view(self, name: str) -> None:
        if name not in self.views:
            return
        self.views[name].tkraise()
        for n, btn in self.nav_buttons.items():
            btn.configure(fg_color=("gray80", "gray25") if n == name else "transparent")
        view = self.views[name]
        if hasattr(view, "on_show"):
            view.on_show()

    def reload_config(self) -> None:
        try:
            self.cfg = load_config(self.config_path, self.env_path)
            self.load_error = None
        except Exception as e:
            self.cfg = None
            self.load_error = str(e)
            error("Error cargando config.yaml", self.load_error)

    def _start_polling(self) -> None:
        for view in self.views.values():
            if hasattr(view, "tick"):
                view.tick()
        self.after(1000, self._start_polling)
