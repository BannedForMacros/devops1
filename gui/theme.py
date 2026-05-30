"""Constantes visuales reutilizables."""
import customtkinter as ctk

PRIMARY = "#1f6aa5"
PRIMARY_HOVER = "#144870"
SUCCESS = "#16a34a"
ERROR = "#dc2626"
WARN = "#d97706"
MUTED_DARK = "#9aa0a6"
MUTED_LIGHT = "#5f6368"
CARD_BORDER_DARK = "#2b2b2b"
CARD_BORDER_LIGHT = "#d0d0d0"


def font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


def title_font() -> ctk.CTkFont:
    return font(20, "bold")


def subtitle_font() -> ctk.CTkFont:
    return font(15, "bold")
