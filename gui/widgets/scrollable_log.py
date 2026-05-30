"""Visor de logs con autoscroll y refresco periódico."""
from __future__ import annotations

from pathlib import Path

import customtkinter as ctk

from gui import theme


class LogViewer(ctk.CTkFrame):
    def __init__(self, master, log_file: Path):
        super().__init__(master)
        self.log_file = log_file
        self._last_size = 0
        self._auto_scroll = True

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Toolbar
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        bar.grid_columnconfigure(2, weight=1)

        self.btn_clear = ctk.CTkButton(
            bar, text="Limpiar archivo", width=120,
            fg_color=theme.ERROR, hover_color="#a31919",
            command=self.clear_log_file,
        )
        self.btn_clear.grid(row=0, column=0, padx=(0, 8))

        self.btn_reload = ctk.CTkButton(
            bar, text="Recargar", width=100, command=self.reload,
        )
        self.btn_reload.grid(row=0, column=1)

        self.path_lbl = ctk.CTkLabel(
            bar, text=str(self.log_file), font=theme.font(11),
            text_color=theme.MUTED_DARK, anchor="e",
        )
        self.path_lbl.grid(row=0, column=2, sticky="e", padx=8)

        # Textbox
        self.text = ctk.CTkTextbox(self, font=("Consolas", 11), wrap="none")
        self.text.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.text.configure(state="disabled")

    def reload(self) -> None:
        self._last_size = 0
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
        self.poll()

    def poll(self) -> None:
        try:
            if self.log_file.exists():
                size = self.log_file.stat().st_size
                if size > self._last_size:
                    with self.log_file.open("r", encoding="utf-8", errors="replace") as f:
                        f.seek(self._last_size)
                        new_data = f.read()
                    self._last_size = size
                    self.text.configure(state="normal")
                    self.text.insert("end", new_data)
                    self.text.configure(state="disabled")
                    if self._auto_scroll:
                        self.text.see("end")
                elif size < self._last_size:
                    self.reload()
                    return
        except Exception:
            pass

    def clear_log_file(self) -> None:
        from gui.widgets.dialogs import confirm
        if not confirm("Limpiar log", "¿Borrar el archivo de log? Esta acción no se puede deshacer.", danger=True):
            return
        try:
            self.log_file.write_text("", encoding="utf-8")
        except Exception:
            pass
        self.reload()
