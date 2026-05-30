"""Visor de logs/backup.log con autoscroll."""
from __future__ import annotations

import customtkinter as ctk

from gui import theme
from gui.widgets.scrollable_log import LogViewer


class LogsView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(self, text="Logs", font=theme.title_font()).grid(
            row=0, column=0, sticky="w", padx=20, pady=(20, 6)
        )
        self.viewer = LogViewer(self, app.log_file)
        self.viewer.grid(row=1, column=0, sticky="nsew", padx=14, pady=(6, 12))

    def on_show(self):
        self.viewer.reload()

    def tick(self):
        self.viewer.poll()
