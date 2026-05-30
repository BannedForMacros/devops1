"""Diálogos comunes (confirm/info/error) y toast no-bloqueante."""
from __future__ import annotations

import customtkinter as ctk
from tkinter import messagebox

from gui import theme


def confirm(title: str, message: str, danger: bool = False) -> bool:
    icon = "warning" if danger else "question"
    return messagebox.askyesno(title, message, icon=icon)


def info(title: str, message: str) -> None:
    messagebox.showinfo(title, message)


def error(title: str, message: str) -> None:
    messagebox.showerror(title, message)


class Toast(ctk.CTkToplevel):
    """Notificación efímera, esquina inferior derecha. Se cierra sola."""
    def __init__(self, master, text: str, color: str = theme.SUCCESS, duration_ms: int = 2500):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=color)

        label = ctk.CTkLabel(self, text=text, font=theme.font(13, "bold"),
                             text_color="white", padx=16, pady=10)
        label.pack()

        self.update_idletasks()
        master.update_idletasks()
        x = master.winfo_rootx() + master.winfo_width() - self.winfo_width() - 20
        y = master.winfo_rooty() + master.winfo_height() - self.winfo_height() - 20
        self.geometry(f"+{x}+{y}")

        self.after(duration_ms, self.destroy)
