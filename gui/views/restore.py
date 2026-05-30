"""Asistente de restore con safeguards explicitos."""
from __future__ import annotations

from pathlib import Path

import customtkinter as ctk

from gui import theme
from gui.widgets.dialogs import Toast, confirm, error, info
from gui.workers import run_in_thread
from lib.restore import restore_project


class RestoreView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(99, weight=1)

        ctk.CTkLabel(self, text="Restore", font=theme.title_font()).grid(
            row=0, column=0, sticky="w", padx=20, pady=(20, 6)
        )
        ctk.CTkLabel(
            self, text="Restaura un backup local hacia el VPS. Por defecto se restaura "
            "a una BD/ruta de prueba. Activa 'Sobrescribir produccion' bajo tu propio riesgo.",
            font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w", justify="left",
            wraplength=900,
        ).grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))

        form = ctk.CTkFrame(self, corner_radius=10, border_width=1)
        form.grid(row=2, column=0, sticky="ew", padx=16, pady=8)
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="Proyecto", font=theme.font(12), anchor="w").grid(
            row=0, column=0, sticky="w", padx=14, pady=(14, 0)
        )
        self.opt_project = ctk.CTkOptionMenu(form, values=[""], command=self._on_project_change)
        self.opt_project.grid(row=0, column=1, sticky="ew", padx=14, pady=(14, 0))

        ctk.CTkLabel(form, text="Fecha del backup", font=theme.font(12), anchor="w").grid(
            row=1, column=0, sticky="w", padx=14, pady=(10, 0)
        )
        self.opt_date = ctk.CTkOptionMenu(form, values=[""])
        self.opt_date.grid(row=1, column=1, sticky="ew", padx=14, pady=(10, 0))

        # Mode toggle: test vs production
        self.var_force = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            form, text="SOBRESCRIBIR PRODUCCION (--force)",
            variable=self.var_force, command=self._on_force_change,
            text_color=theme.ERROR, font=theme.font(12, "bold"),
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 6))

        ctk.CTkLabel(form, text="Nombre BD destino (modo prueba)", font=theme.font(12), anchor="w").grid(
            row=3, column=0, sticky="w", padx=14, pady=(10, 0)
        )
        self.e_target_db = ctk.CTkEntry(form, height=32)
        self.e_target_db.grid(row=3, column=1, sticky="ew", padx=14, pady=(10, 0))

        ctk.CTkLabel(form, text="Ruta uploads destino (modo prueba)", font=theme.font(12), anchor="w").grid(
            row=4, column=0, sticky="w", padx=14, pady=(8, 0)
        )
        self.e_target_uploads = ctk.CTkEntry(form, height=32)
        self.e_target_uploads.grid(row=4, column=1, sticky="ew", padx=14, pady=(8, 0))

        self.var_skip_db = ctk.BooleanVar(value=False)
        self.var_skip_up = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(form, text="Saltar BD", variable=self.var_skip_db).grid(
            row=5, column=0, sticky="w", padx=14, pady=(10, 14)
        )
        ctk.CTkCheckBox(form, text="Saltar uploads", variable=self.var_skip_up).grid(
            row=5, column=1, sticky="w", padx=14, pady=(10, 14)
        )

        # Action
        self.btn_run = ctk.CTkButton(
            self, text="Ejecutar restore", height=42, width=240,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            font=theme.font(13, "bold"),
            command=self.run_restore,
        )
        self.btn_run.grid(row=3, column=0, padx=22, pady=14, sticky="w")

        # Output area
        self.output = ctk.CTkTextbox(self, font=("Consolas", 11), height=200)
        self.output.grid(row=4, column=0, sticky="nsew", padx=16, pady=(0, 14))
        self.output.configure(state="disabled")

    def on_show(self):
        cfg = self.app.cfg
        if not cfg:
            return
        # Build list of "vps/project"
        items = []
        for v in cfg.vps:
            for p in v.projects:
                items.append(f"{v.name}/{p.name}")
        if not items:
            items = [""]
        self.opt_project.configure(values=items)
        self.opt_project.set(items[0])
        self._on_project_change(items[0])

    def _on_project_change(self, value: str):
        if not value or "/" not in value:
            self.opt_date.configure(values=[""])
            self.opt_date.set("")
            return
        vps_name, project_name = value.split("/", 1)
        cfg = self.app.cfg
        # Buscar fechas disponibles
        dates: list[str] = []
        root = cfg.global_.local_root
        if root.exists():
            for f in sorted(root.iterdir(), reverse=True):
                if not f.is_dir() or len(f.name) != 10:
                    continue
                if (f / f"{vps_name}__{project_name}").exists():
                    dates.append(f.name)
        if not dates:
            dates = [""]
        self.opt_date.configure(values=dates)
        self.opt_date.set(dates[0])

        # Sugerir target_db de prueba
        for v in cfg.vps:
            if v.name == vps_name:
                for p in v.projects:
                    if p.name == project_name:
                        self.e_target_db.delete(0, "end")
                        self.e_target_db.insert(0, f"{p.db}_restore_test")
                        self.e_target_uploads.delete(0, "end")
                        self.e_target_uploads.insert(0, f"/tmp/restore_{p.name}")
                        return

    def _on_force_change(self):
        if self.var_force.get():
            self.e_target_db.delete(0, "end")
            self.e_target_uploads.delete(0, "end")

    def run_restore(self):
        cfg = self.app.cfg
        sel = self.opt_project.get()
        date_str = self.opt_date.get()
        if not sel or "/" not in sel or not date_str:
            error("Falta seleccion", "Selecciona proyecto y fecha")
            return
        _, project_name = sel.split("/", 1)

        target_db = self.e_target_db.get().strip() or None
        target_uploads = self.e_target_uploads.get().strip() or None
        force = self.var_force.get()
        skip_db = self.var_skip_db.get()
        skip_up = self.var_skip_up.get()

        if force:
            if not confirm(
                "Confirmar restore destructivo",
                f"Vas a SOBRESCRIBIR la BD y/o uploads productivos de '{project_name}'.\n\n"
                "Esta operacion NO se puede deshacer.\n\n¿Continuar?",
                danger=True,
            ):
                return

        self.btn_run.configure(state="disabled", text="Restaurando...")
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("end", f"Iniciando restore: {sel} @ {date_str}\n")
        self.output.configure(state="disabled")

        def task():
            return restore_project(
                cfg,
                project_name=project_name,
                date_str=date_str,
                target_db=target_db,
                target_uploads_path=target_uploads,
                skip_db=skip_db,
                skip_uploads=skip_up,
                force=force,
            )

        run_in_thread(
            self.app, task,
            on_done=self._on_done,
            on_error=lambda e: self._on_done(99, err=str(e)),
        )

    def _on_done(self, exit_code, err: str | None = None):
        self.btn_run.configure(state="normal", text="Ejecutar restore")
        self.output.configure(state="normal")
        if err:
            self.output.insert("end", f"\nERROR: {err}\n")
            color = theme.ERROR
        elif exit_code == 0:
            self.output.insert("end", "\nRESTORE OK\n")
            color = theme.SUCCESS
        else:
            self.output.insert("end", f"\nRestore termino con codigo {exit_code} (mira logs)\n")
            color = theme.ERROR
        self.output.configure(state="disabled")
        Toast(self.app, f"Restore exit={exit_code}", color=color)
