"""Tarjeta visual de un proyecto en el dashboard."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

import customtkinter as ctk

from gui import theme


def _human(b: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f}{unit}"
        b /= 1024
    return f"{b:.1f}TB"


class ProjectCard(ctk.CTkFrame):
    def __init__(
        self,
        master,
        vps_name: str,
        project_name: str,
        db: str,
        uploads_path: str,
        last_date: Optional[str],
        db_size: Optional[int],
        uploads_size: Optional[int],
        on_run: Callable[[str, str], None],
    ):
        super().__init__(master, corner_radius=10, border_width=1)
        self.vps_name = vps_name
        self.project_name = project_name

        # Title row
        title = ctk.CTkLabel(self, text=f"{project_name}", font=theme.subtitle_font(), anchor="w")
        title.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 0))

        sub = ctk.CTkLabel(
            self, text=f"{vps_name}  ·  db: {db}", font=theme.font(11),
            text_color=theme.MUTED_DARK, anchor="w",
        )
        sub.grid(row=1, column=0, sticky="ew", padx=14)

        # Status badge
        if last_date:
            status_text = f"Último: {last_date}"
            status_color = theme.SUCCESS
        else:
            status_text = "Sin backup todavía"
            status_color = theme.WARN
        status = ctk.CTkLabel(
            self, text=status_text, font=theme.font(11, "bold"),
            text_color=status_color, anchor="w",
        )
        status.grid(row=2, column=0, sticky="ew", padx=14, pady=(8, 0))

        # Sizes
        db_str = _human(db_size) if db_size else "—"
        up_str = _human(uploads_size) if uploads_size else "—"
        sizes = ctk.CTkLabel(
            self,
            text=f"BD: {db_str}   Uploads: {up_str}",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w",
        )
        sizes.grid(row=3, column=0, sticky="ew", padx=14)

        # Uploads path
        ul = ctk.CTkLabel(
            self, text=uploads_path, font=theme.font(10),
            text_color=theme.MUTED_DARK, anchor="w",
        )
        ul.grid(row=4, column=0, sticky="ew", padx=14, pady=(2, 8))

        # Run button
        btn = ctk.CTkButton(
            self, text="Ejecutar ahora", height=32,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            font=theme.font(12, "bold"),
            command=lambda: on_run(vps_name, project_name),
        )
        btn.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 12))
        self.run_button = btn

        self.grid_columnconfigure(0, weight=1)

    def set_busy(self, busy: bool, text: str = "Ejecutando..."):
        if busy:
            self.run_button.configure(state="disabled", text=text)
        else:
            self.run_button.configure(state="normal", text="Ejecutar ahora")
