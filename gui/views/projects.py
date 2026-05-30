"""Editor CRUD de VPS y proyectos."""
from __future__ import annotations

import customtkinter as ctk

from gui import theme
from gui.widgets.dialogs import Toast, confirm, error, info
from lib.config import ProjectConfig, VpsConfig, save_config


class _FormDialog(ctk.CTkToplevel):
    """Dialogo modal generico con campos label+entry. Devuelve dict por self.result."""
    def __init__(self, parent, title: str, fields: list[tuple[str, str, str]]):
        # fields: lista de (key, label, initial)
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.geometry("520x520")
        self.result: dict | None = None

        self.grid_columnconfigure(0, weight=1)
        self.entries: dict[str, ctk.CTkEntry] = {}

        ctk.CTkLabel(self, text=title, font=theme.subtitle_font()).grid(
            row=0, column=0, padx=20, pady=(18, 12), sticky="w"
        )
        for i, (key, label, initial) in enumerate(fields, start=1):
            ctk.CTkLabel(self, text=label, font=theme.font(12), anchor="w").grid(
                row=i * 2, column=0, sticky="ew", padx=20, pady=(8, 0)
            )
            e = ctk.CTkEntry(self, height=32)
            e.insert(0, initial)
            e.grid(row=i * 2 + 1, column=0, sticky="ew", padx=20)
            self.entries[key] = e

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=99, column=0, sticky="ew", padx=20, pady=18)
        btn_row.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            btn_row, text="Cancelar", width=120, fg_color="gray",
            hover_color="#4b5563", command=self._cancel,
        ).grid(row=0, column=1, padx=(0, 10))

        ctk.CTkButton(
            btn_row, text="Guardar", width=140,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            command=self._save,
        ).grid(row=0, column=2)

        self.after(100, self.grab_set)
        self.bind("<Escape>", lambda _: self._cancel())

    def _save(self):
        self.result = {k: e.get().strip() for k, e in self.entries.items()}
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()


def _open_form(parent, title: str, fields: list[tuple[str, str, str]]) -> dict | None:
    dlg = _FormDialog(parent, title, fields)
    parent.wait_window(dlg)
    return dlg.result


class ProjectsView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 6))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Proyectos", font=theme.title_font()).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkButton(
            header, text="+ VPS", width=120, height=34,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            command=self.add_vps,
        ).grid(row=0, column=1)

        ctk.CTkLabel(
            self, text="Cada VPS agrupa sus proyectos. Los nombres deben ser unicos en todo el sistema.",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=22)

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=2, column=0, sticky="nsew", padx=14, pady=10)
        self.scroll.grid_columnconfigure(0, weight=1)

    def on_show(self):
        self.refresh()

    def refresh(self):
        for w in self.scroll.winfo_children():
            w.destroy()
        cfg = self.app.cfg
        if not cfg:
            ctk.CTkLabel(
                self.scroll, text="No hay config cargada.", text_color=theme.WARN,
                font=theme.font(13),
            ).grid(row=0, column=0, padx=20, pady=20, sticky="w")
            return

        for vps_idx, vps in enumerate(cfg.vps):
            self._render_vps(vps_idx, vps)

    def _render_vps(self, vps_idx: int, vps):
        frame = ctk.CTkFrame(self.scroll, corner_radius=10, border_width=1)
        frame.grid(sticky="ew", padx=4, pady=6)
        frame.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header, text=f"{vps.name}", font=theme.subtitle_font(), anchor="w",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header, text=f"{vps.user}@{vps.host}:{vps.port}",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w",
        ).grid(row=1, column=0, sticky="w")

        ctk.CTkButton(
            header, text="+ Proyecto", width=110, height=28,
            command=lambda i=vps_idx: self.add_project(i),
        ).grid(row=0, column=1, rowspan=2, padx=4)
        ctk.CTkButton(
            header, text="Editar", width=80, height=28,
            command=lambda i=vps_idx: self.edit_vps(i),
        ).grid(row=0, column=2, rowspan=2, padx=4)
        ctk.CTkButton(
            header, text="Borrar", width=80, height=28,
            fg_color=theme.ERROR, hover_color="#991b1b",
            command=lambda i=vps_idx: self.delete_vps(i),
        ).grid(row=0, column=3, rowspan=2, padx=4)

        for pi, p in enumerate(vps.projects):
            row = ctk.CTkFrame(frame, fg_color=("gray90", "gray20"), corner_radius=6)
            row.grid(sticky="ew", padx=10, pady=4)
            row.grid_columnconfigure(0, weight=1)

            txt = (f"{p.name}\n"
                   f"db: {p.db}  ·  user: {p.db_user}\n"
                   f"uploads: {p.uploads_path}")
            ctk.CTkLabel(row, text=txt, font=theme.font(11), anchor="w", justify="left").grid(
                row=0, column=0, sticky="ew", padx=10, pady=8
            )
            ctk.CTkButton(
                row, text="Editar", width=70, height=26,
                command=lambda vi=vps_idx, ppi=pi: self.edit_project(vi, ppi),
            ).grid(row=0, column=1, padx=4)
            ctk.CTkButton(
                row, text="Borrar", width=70, height=26,
                fg_color=theme.ERROR, hover_color="#991b1b",
                command=lambda vi=vps_idx, ppi=pi: self.delete_project(vi, ppi),
            ).grid(row=0, column=2, padx=(4, 10))

        if not vps.projects:
            ctk.CTkLabel(
                frame, text="(Sin proyectos aun, anade uno con + Proyecto)",
                font=theme.font(11), text_color=theme.MUTED_DARK,
            ).grid(sticky="w", padx=14, pady=(2, 10))

    def _save(self):
        try:
            save_config(self.app.cfg, self.app.config_path)
            self.app.reload_config()
            Toast(self.app, "Guardado", color=theme.SUCCESS)
            self.refresh()
            # Refrescar dashboard tambien
            if "dashboard" in self.app.views:
                self.app.views["dashboard"].refresh()
        except Exception as e:
            error("Error guardando", str(e))

    # --- VPS CRUD ---
    def add_vps(self):
        data = _open_form(self.app, "Anadir VPS", [
            ("name", "Nombre (unico, sin espacios)", ""),
            ("host", "Host (IP o dominio)", ""),
            ("user", "Usuario SSH", "root"),
            ("port", "Puerto SSH", "22"),
        ])
        if not data:
            return
        if not data["name"] or not data["host"]:
            error("Datos incompletos", "name y host son obligatorios")
            return
        if any(v.name == data["name"] for v in self.app.cfg.vps):
            error("Duplicado", f"Ya existe un VPS llamado '{data['name']}'")
            return
        self.app.cfg.vps.append(VpsConfig(
            name=data["name"], host=data["host"], user=data["user"] or "root",
            port=int(data["port"] or 22), projects=[],
        ))
        self._save()

    def edit_vps(self, idx: int):
        v = self.app.cfg.vps[idx]
        data = _open_form(self.app, f"Editar VPS '{v.name}'", [
            ("name", "Nombre", v.name),
            ("host", "Host", v.host),
            ("user", "Usuario SSH", v.user),
            ("port", "Puerto SSH", str(v.port)),
        ])
        if not data:
            return
        v.name = data["name"] or v.name
        v.host = data["host"] or v.host
        v.user = data["user"] or v.user
        try:
            v.port = int(data["port"] or v.port)
        except ValueError:
            error("Puerto invalido", "Debe ser un numero entero")
            return
        self._save()

    def delete_vps(self, idx: int):
        v = self.app.cfg.vps[idx]
        if not confirm(
            "Borrar VPS",
            f"Borrar VPS '{v.name}' y sus {len(v.projects)} proyecto(s)?\n"
            f"Los backups locales NO se borraran.",
            danger=True,
        ):
            return
        del self.app.cfg.vps[idx]
        self._save()

    # --- Project CRUD ---
    def add_project(self, vps_idx: int):
        data = _open_form(self.app, "Anadir proyecto", [
            ("name", "Nombre (unico globalmente)", ""),
            ("db", "Base de datos PostgreSQL", ""),
            ("db_user", "Usuario PG (peer auth)", "postgres"),
            ("uploads_path", "Ruta de uploads en el VPS", "/var/www/html/PROYECTO/storage/app"),
        ])
        if not data:
            return
        if not (data["name"] and data["db"] and data["uploads_path"]):
            error("Datos incompletos", "name, db y uploads_path son obligatorios")
            return
        for v in self.app.cfg.vps:
            if any(p.name == data["name"] for p in v.projects):
                error("Duplicado", f"Ya existe un proyecto llamado '{data['name']}'")
                return
        self.app.cfg.vps[vps_idx].projects.append(ProjectConfig(
            name=data["name"], db=data["db"],
            db_user=data["db_user"] or "postgres",
            uploads_path=data["uploads_path"],
        ))
        self._save()

    def edit_project(self, vps_idx: int, p_idx: int):
        p = self.app.cfg.vps[vps_idx].projects[p_idx]
        data = _open_form(self.app, f"Editar proyecto '{p.name}'", [
            ("name", "Nombre", p.name),
            ("db", "Base de datos PostgreSQL", p.db),
            ("db_user", "Usuario PG (peer auth)", p.db_user),
            ("uploads_path", "Ruta de uploads en el VPS", p.uploads_path),
        ])
        if not data:
            return
        p.name = data["name"] or p.name
        p.db = data["db"] or p.db
        p.db_user = data["db_user"] or p.db_user
        p.uploads_path = data["uploads_path"] or p.uploads_path
        self._save()

    def delete_project(self, vps_idx: int, p_idx: int):
        p = self.app.cfg.vps[vps_idx].projects[p_idx]
        if not confirm(
            "Borrar proyecto",
            f"Borrar proyecto '{p.name}'?\nLos backups locales NO se borraran.",
            danger=True,
        ):
            return
        del self.app.cfg.vps[vps_idx].projects[p_idx]
        self._save()
